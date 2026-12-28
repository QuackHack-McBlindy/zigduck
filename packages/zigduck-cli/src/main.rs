use std::{
    fs,
    path::{Path, PathBuf},
    time::{Duration, SystemTime, UNIX_EPOCH},
    net::{ToSocketAddrs, UdpSocket},
    collections::HashMap,
    sync::atomic::{AtomicU64, Ordering},
};
use clap::{
    Parser,
    ValueEnum,
};
use rand:: {
    Rng,
    seq::SliceRandom,
};
use ducktrace_logger::*;
use serde::{Deserialize, Serialize};
use rumqttc::{Client, MqttOptions, QoS};
use anyhow::{Result, Context};
use colored::*;
use reqwest::blocking::Client as HttpClient;
use clap::Subcommand;
use comfy_table::presets::UTF8_FULL;
use comfy_table::*;




#[derive(Debug, Deserialize, Clone)]
struct CliConfig {
    mosquitto: Option<MosquittoConfig>,
    hue: Option<HueConfig>,
    api: Option<ApiConfig>,
}

#[derive(Debug, Deserialize, Clone)]
struct ApiConfig {
    url: Option<String>,
    url_file: Option<String>,
    password_file: Option<String>,
}

#[derive(Debug, Deserialize, Clone)]
struct MosquittoConfig {
    broker: String,
    user: String,
    password_file: Option<String>,
    #[serde(default = "default_base_topic")]
    base_topic: String,
}

fn default_base_topic() -> String {
    "zigbee2mqtt".to_string()
}

#[derive(Debug, Deserialize, Clone)]
struct HueConfig {
    bridge_ip: Option<String>,
    password_file: Option<String>,
    sync_box_ip: Option<String>,
    sync_box_token_file: Option<String>,
}





#[derive(Subcommand, Debug)]
enum Commands {
    #[command(name = "timer")]
    Timer {
        #[command(subcommand)]
        action: TimerAction,
    },
    #[command(name = "alarm")]
    Alarm {
        #[command(subcommand)]
        action: AlarmAction,
    },
    #[command(name = "snapshot")]
    Snapshot {
        #[command(subcommand)]
        action: SnapshotAction,
    },
    #[command(name = "hue")]
    Hue {
        #[command(subcommand)]
        action: HueAction,
    },
}

#[derive(Subcommand, Debug)]
enum AlarmAction {
    List,
    Add {
        #[arg(long)]
        hours: u8,
        #[arg(long)]
        minutes: u8,
        #[arg(long)]
        name: String,
        #[arg(long)]
        days: Option<String>,
        #[arg(long, help = "MQTT topic to publish when alarm fires")]
        topic: Option<String>,
        #[arg(long, help = "MQTT payload to publish")]
        payload: Option<String>,
    },
    Remove {
        #[arg(long, help = "Alarm time as HH:MM (e.g., 11:42)")]
        time: String,
        #[arg(long, help = "Optional comma-separated days (0=Sunday, 6=Saturday)")]
        days: Option<String>,
    },
    Toggle {
        #[arg(long, help = "Alarm time as HH:MM (e.g., 11:42)")]
        time: String,
        #[arg(long, help = "Optional comma-separated days (0=Sunday, 6=Saturday)")]
        days: Option<String>,
    },
}

#[derive(Subcommand, Debug)]
enum SnapshotAction {
    Create {
        name: String,
        #[arg(long, default_value = "global")]
        scope: String,
        #[arg(long)]
        room: Option<String>,
        #[arg(long, value_delimiter = ',')]
        devices: Option<Vec<String>>,
    },
    Restore {
        name: String,
    },
}

#[derive(Subcommand, Debug)]
enum HueAction {
    Bridge {
        #[command(subcommand)]
        action: HueBridgeAction,
    },
    Sync {
        #[command(subcommand)]
        action: HueSyncAction,
    },
}

#[derive(Subcommand, Debug)]
enum HueBridgeAction {
    Lights,
    LightRaw { id: u16 },
    LightInfo { name: String },
    Scenes,
    Groups,
    Scene { id: String },
    Group {
        id: String,
        #[command(subcommand)]
        action: HueGroupAction,
    },
}

#[derive(Subcommand, Debug)]
enum HueGroupAction {
    On,
    Off,
    Bri { value: u8 },
}

#[derive(Subcommand, Debug)]
enum HueSyncAction {
    On,
    Off,
    Toggle,
    Status,
    Mode { #[arg(value_enum)] mode: SyncMode },
    Intensity { #[arg(value_enum)] level: SyncIntensity },
    Brightness { value: u8 },
    HdmiInput { input: u8 },
    EntertainmentArea { id: String },
}

#[derive(Clone, ValueEnum, Debug)]
enum SyncMode { Video, Music, Game }

#[derive(Clone, ValueEnum, Debug)]
enum SyncIntensity { Subtle, Moderate, High, Intense }

#[derive(Subcommand, Debug)]
enum TimerAction {
    List,
    Set {
        #[arg(long, help = "Hours")]
        hours: Option<u32>,
        #[arg(long, help = "Minutes")]
        minutes: Option<u32>,
        #[arg(long, help = "Seconds")]
        seconds: Option<u32>,
        #[arg(long, help = "MQTT topic to publish when timer fires")]
        topic: Option<String>,
        #[arg(long, help = "MQTT payload to publish")]
        payload: Option<String>,
        #[arg(long, help = "Human‑readable name for the timer")]
        name: Option<String>,
    },
    Pause {
        #[arg(long, help = "Timer ID")]
        id: u64,
    },
    Resume {
        #[arg(long, help = "Timer ID")]
        id: u64,
    },
    Cancel {
        #[arg(long, help = "Timer ID")]
        id: u64,
    },
}

#[derive(Parser)]
#[command(
    name = "zigduck-cli",
    author = "QuackHack-McBlindy",
    about = "High-performance unified home automation controller",
    long_about = "Control Zigbee and Hue devices, scenes, and automations with Rust speed and reliability",
    disable_version_flag = true
)]
struct Cli {
    #[arg(long, short, help = "MQTT broker host", env = "MQTT_BROKER", default_value = "127.0.0.1")]
    broker: String,

    #[arg(long, short = 'u', help = "MQTT username", env = "MQTT_USER", default_value = "mqtt")]
    user: String,

    #[arg(long, help = "MQTT password file", env = "MQTT_PASSWORD_FILE")]
    password_file: Option<PathBuf>,

    #[arg(long, help = "MQTT password", env = "MQTT_PASSWORD")]
    password: Option<String>,

    #[arg(long, short = 'v', action = clap::ArgAction::Count, help = "Verbosity level")]
    verbose: u8,

    #[arg(long, help = "Path to devices configuration", env = "DEVICES_CONFIG")]
    devices_config: Option<PathBuf>,

    #[arg(long, help = "Path to scenes configuration", env = "SCENES_CONFIG")]
    scenes_config: Option<PathBuf>,

    #[arg(long, help = "Hue Bridge IP", env = "HUE_BRIDGE_IP")]
    hue_bridge_ip: Option<String>,

    #[arg(long, help = "Hue Bridge API key", env = "HUE_API_KEY")]
    hue_api_key: Option<String>,

    #[arg(long, help = "Hue Bridge API key file", env = "HUE_KEY_FILE")]
    hue_key_file: Option<PathBuf>,

    #[arg(long, help = "Hue Sync Box IP", env = "HUE_SYNC_BOX_IP")]
    hue_sync_box_ip: Option<String>,

    #[arg(long, help = "Hue Sync Box token (Bearer JWT)", env = "HUE_SYNC_BOX_TOKEN")]
    hue_sync_box_token: Option<String>,

    #[arg(long, help = "Hue Sync Box token file", env = "HUE_SYNC_BOX_TOKEN_FILE")]
    hue_sync_box_token_file: Option<PathBuf>,

    #[arg(long, help = "Device name (friendly name)")]
    device: Option<String>,

    #[arg(long, help = "Room name")]
    room: Option<String>,

    #[arg(long, help = "Scene name")]
    scene: Option<String>,

    #[arg(long, help = "List devices, rooms, scenes, lights, or sensors")]
    list: Option<Option<ListType>>,

    #[arg(long, help = "Show a formatted device status table including state, battery, temperature")]
    status: bool,

    #[arg(long, help = "Dump full state.json (all devices) as JSON")]
    state_json: bool,

    #[arg(long, num_args = 0..=1, default_missing_value = "true", help = "Get temperature readings from devices in a room (requires --room)")]
    get_temp: Option<String>,

    #[arg(long, num_args = 0..=1, default_missing_value = "true", help = "Get battery level for a device (requires --device)")]
    get_bat: Option<String>,

    #[arg(long, help = "Send a notification to the API (message text)")]
    notify: Option<String>,

    #[arg(long, requires = "notify", help = "Optional tag; a new notification with the same tag replaces the old one")]
    tag: Option<String>,

    #[arg(long, help = "Get all notifications as JSON")]
    get_notify: bool,

    #[arg(long, help = "Clear all notifications")]
    clear_notify: bool,

    #[arg(long, help = "Get all cards (with resolved value, details, history) as JSON")]
    cards: bool,

    #[arg(long, help = "Path to local state.json (overrides API fetch)", env = "ZIGDUCK_STATE_FILE")]
    state_file: Option<PathBuf>,

    #[arg(long, num_args(0..=1), default_missing_value = "120", help = "Pairing duration in seconds (default: 120)")]
    pair: Option<Option<u16>>,

    #[arg(long, num_args = 0..=1, default_missing_value = "true", help = "Control all lights (optional true/false)")]
    all_lights: Option<String>,

    #[arg(long, help = "Control all blinds globally (up or down)")]
    blinds: Option<String>,

    #[arg(long, help = "Room name for cheap mode")]
    cheap_mode: Option<String>,

    #[arg(long, requires = "topic", help = "Publish a raw MQTT message")]
    publish: bool,

    #[arg(long, help = "Subscribe to MQTT messages and print them live (use with --device, --room, or --topic; defaults to <base_topic>/#)")]
    subscribe: bool,

    #[arg(long, help = "MQTT topic (used with --publish or --subscribe)")]
    topic: Option<String>,

    #[arg(long, help = "Send raw JSON to a device")]
    json_cmd: bool,

    #[arg(long, help = "Device state: on/off/toggle/max/dark")]
    state: Option<String>,

    #[arg(long, help = "Brightness percentage (1-100)")]
    brightness: Option<u8>,

    #[arg(long, help = "Color name or hex code")]
    color: Option<String>,

    #[arg(long, help = "Color temperature (153-500)")]
    temperature: Option<u16>,

    #[arg(long, requires = "device", help = "Transition time in seconds")]
    transition: Option<f32>,

    #[arg(long, help = "Raw JSON payload (used with --json-cmd or --publish)")]
    payload: Option<String>,

    #[arg(long, value_enum, default_value = "auto", requires = "json_cmd", help = "Backend type (auto/zigbee/hue)")]
    backend: BackendType,

    #[arg(long, requires = "list", help = "Output list as JSON")]
    json_output: bool,

    #[arg(long, requires = "pair", help = "Watch for new devices during pairing")]
    watch: bool,

    #[arg(long, requires = "scene", help = "Pick a random scene")]
    random: bool,

    #[arg(long, requires = "scene", help = "Restrict scene to a specific room")]
    scene_room: Option<String>,

    #[arg(long, default_value_t = 300, requires = "cheap_mode", help = "Delay in seconds for cheap mode")]
    delay: u64,

    #[command(subcommand)]
    command: Option<Commands>,

    #[arg(long, help = "zigduck API URL", env = "API_URL")]
    api_url: Option<String>,

    #[arg(long, help = "File containing API password", env = "API_PASSWORD_FILE")]
    api_password_file: Option<PathBuf>,

    #[arg(long, help = "API password directly", env = "API_PASSWORD")]
    api_password: Option<String>,
}

#[derive(Clone, ValueEnum)]
enum DeviceState {
    On,
    Off,
    Toggle,
}

#[derive(Clone, ValueEnum)]
enum ListType {
    Devices,
    Rooms,
    Scenes,
    Lights,
    Sensors,
}

#[derive(Clone, ValueEnum)]
enum BackendType {
    Auto,
    Zigbee,
    Hue,
}



#[derive(Debug, Clone, Serialize, Deserialize)]
struct DeviceConfig {
    friendly_name: String,
    #[serde(default)]
    aliases: Vec<String>,
    room: String,
    #[serde(rename = "type")]
    device_type: String,
    #[serde(default = "default_endpoint")]
    endpoint: u8,
    #[serde(default)]
    icon: Option<String>,
    #[serde(default)]
    battery_type: Option<String>,
    hue_id: Option<u16>,
    supports_color: Option<bool>,
    supports_temperature: Option<bool>,
}

fn default_endpoint() -> u8 {
    11
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct SceneConfig {
    #[serde(default)]
    friendly_name: Option<String>,
    #[serde(default)]
    aliases: Vec<String>,
    devices: HashMap<String, serde_json::Value>,
}



struct HueClient {
    base_url: String,
    client: HttpClient,
}

impl HueClient {
    fn new(bridge_ip: &str, api_key: &str) -> Result<Self> {
        let base_url = format!("http://{}/api/{}", bridge_ip, api_key);
        Ok(Self {
            base_url,
            client: HttpClient::new(),
        })
    }

    fn set_light_state(&self, light_id: u16, state: serde_json::Value) -> Result<()> {
        let url = format!("{}/lights/{}/state", self.base_url, light_id);
        let response = self.client
            .put(&url)
            .json(&state)
            .send()
            .context("Failed to send Hue API request")?;
        if !response.status().is_success() {
            let status = response.status();
            let body = response.text().unwrap_or_default();
            anyhow::bail!("Hue API error {}: {}", status, body);
        }
        Ok(())
    }

    fn get_light_state(&self, light_id: u16) -> Result<serde_json::Value> {
        let url = format!("{}/lights/{}", self.base_url, light_id);
        let response = self.client
            .get(&url)
            .send()
            .context("Failed to get Hue light state")?;
        if !response.status().is_success() {
            anyhow::bail!("Failed to get light state: {}", response.status());
        }
        Ok(response.json()?)
    }

    fn get_raw(&self, path: &str) -> Result<serde_json::Value> {
        let url = format!("{}{}", self.base_url, path);
        let resp = self.client.get(&url).send()
            .context("Hue bridge request failed")?;
        if !resp.status().is_success() {
            anyhow::bail!("Hue bridge error {}: {}",
                resp.status(),
                resp.text().unwrap_or_default());
        }
        Ok(resp.json()?)
    }

    fn put_raw(&self, path: &str, body: serde_json::Value) -> Result<serde_json::Value> {
        let url = format!("{}{}", self.base_url, path);
        let resp = self.client.put(&url).json(&body).send()
            .context("Hue bridge request failed")?;
        if !resp.status().is_success() {
            anyhow::bail!("Hue bridge error {}: {}",
                resp.status(),
                resp.text().unwrap_or_default());
        }
        Ok(resp.json().unwrap_or(serde_json::Value::Null))
    }
}

struct SyncBoxClient {
    base_url: String,
    token: String,
    client: HttpClient,
}

impl SyncBoxClient {
    fn new(ip: &str, token: &str) -> Result<Self> {
        let client = HttpClient::builder()
            .danger_accept_invalid_certs(true)
            .build()
            .context("Failed to build Sync Box HTTP client")?;
        Ok(Self {
            base_url: format!("https://{}/api/v1", ip),
            token: token.trim().to_string(),
            client,
        })
    }

    fn get(&self, path: &str) -> Result<serde_json::Value> {
        let url = format!("{}{}", self.base_url, path);
        let resp = self.client
            .get(&url)
            .header("Authorization", format!("Bearer {}", self.token))
            .send()
            .context("Failed to reach Sync Box")?;
        if !resp.status().is_success() {
            anyhow::bail!("Sync Box error {}: {}",
                resp.status(),
                resp.text().unwrap_or_default());
        }
        Ok(resp.json()?)
    }

    fn put(&self, path: &str, body: serde_json::Value) -> Result<serde_json::Value> {
        let url = format!("{}{}", self.base_url, path);
        let resp = self.client
            .put(&url)
            .header("Authorization", format!("Bearer {}", self.token))
            .json(&body)
            .send()
            .context("Failed to reach Sync Box")?;
        if !resp.status().is_success() {
            anyhow::bail!("Sync Box error {}: {}",
                resp.status(),
                resp.text().unwrap_or_default());
        }
        Ok(resp.json().unwrap_or(serde_json::Value::Null))
    }
}




static CLI_MQTT_EVENT_COUNTER: AtomicU64 = AtomicU64::new(1);

struct ZigduckController {
    mqtt_client: Client,
    hue_client: Option<HueClient>,
    sync_box_client: Option<SyncBoxClient>,
    devices: HashMap<String, DeviceConfig>,
    scenes: HashMap<String, SceneConfig>,
    verbose: bool,
    base_topic: String,
    client_ip: Option<String>,
    trigger_type: String,
    trigger_name: String,
    correlation_id: String,
}

fn resolve_client_ip(broker: &str) -> Option<String> {
    let address = (broker, 1883).to_socket_addrs().ok()?.next()?;
    let bind_address = if address.is_ipv4() { "0.0.0.0:0" } else { "[::]:0" };
    let socket = UdpSocket::bind(bind_address).ok()?;
    socket.connect(address).ok()?;
    Some(socket.local_addr().ok()?.ip().to_string())
}

fn mqtt_payload_with_metadata(
    mut payload: serde_json::Value,
    client_ip: Option<&str>,
    trigger_type: &str,
    trigger_name: &str,
    correlation_id: &str,
) -> Result<serde_json::Value> {
    if let Some(object) = payload.as_object_mut() {
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .context("System clock is before UNIX epoch")?
            .as_millis() as u64;
        let event_seq = CLI_MQTT_EVENT_COUNTER.fetch_add(1, Ordering::SeqCst);
        let event_id = format!("cli-{}-{}-{}", std::process::id(), timestamp, event_seq);
        if let Some(ip) = client_ip.filter(|ip| !ip.is_empty()) {
            object.insert("client_id".to_string(), serde_json::Value::String(ip.to_string()));
        }
        object.insert("time".to_string(), serde_json::Value::Number(timestamp.into()));
        let actor_id = std::env::var("ZIGDUCK_ACTOR_ID").ok().filter(|value| !value.trim().is_empty());
        let actor_name = std::env::var("ZIGDUCK_ACTOR_NAME").ok().filter(|value| !value.trim().is_empty());
        let actor_type = if actor_id.is_some() || actor_name.is_some() { "user" } else { "cli" };
        object.insert("metadata".to_string(), serde_json::json!({
            "time": timestamp,
            "actor": { "type": actor_type, "id": actor_id, "name": actor_name, "ip": client_ip },
            "emitter": "cli",
            "trigger": { "type": trigger_type, "name": trigger_name },
            "event_id": event_id,
            "correlation_id": correlation_id
        }));
    }
    Ok(payload)
}

impl ZigduckController {
    fn new(
        broker: String,
        user: String,
        password: String,
        hue_bridge_ip: Option<String>,
        hue_api_key: Option<String>,
        sync_box_ip: Option<String>,
        sync_box_token: Option<String>,
        devices_config: Option<PathBuf>,
        scenes_config: Option<PathBuf>,
        verbose: bool,
        base_topic: String,
    ) -> Result<Self> {
        let client_ip = match std::env::var("ZIGDUCK_CLIENT_IP") {
            Ok(ip) if ip.is_empty() => None,
            Ok(ip) => Some(ip),
            Err(_) => resolve_client_ip(&broker),
        };
        let trigger_type = std::env::var("ZIGDUCK_TRIGGER_TYPE").unwrap_or_else(|_| "manual".to_string());
        let trigger_name = std::env::var("ZIGDUCK_TRIGGER_NAME").unwrap_or_else(|_| "zigduck-cli".to_string());
        let correlation_id = std::env::var("ZIGDUCK_CORRELATION_ID").unwrap_or_else(|_| {
            format!("cli-{}-{}", std::process::id(), SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_millis()).unwrap_or_default())
        });
        let mut mqttoptions = MqttOptions::new("zigduck-cli", &broker, 1883);
        mqttoptions.set_credentials(&user, &password);
        mqttoptions.set_keep_alive(Duration::from_secs(5));

        let hue_client = if let (Some(ip), Some(key)) = (hue_bridge_ip, hue_api_key) {
            Some(HueClient::new(&ip, &key)?)
        } else { None };

        let sync_box_client = if let (Some(ip), Some(tok)) = (sync_box_ip, sync_box_token) {
            Some(SyncBoxClient::new(&ip, &tok)?)
        } else { None };

        let (mqtt_client, mut connection) = Client::new(mqttoptions, 10);

        let mqtt_client_clone = mqtt_client.clone();
        std::thread::spawn(move || {
            for notification in connection.iter() {
                match notification {
                    Ok(_) => {},
                    Err(e) => {
                        eprintln!("MQTT connection error: {}", e);
                        break;
                    }
                }
            }
        });

        std::thread::sleep(Duration::from_millis(100));

        let devices = Self::load_devices(devices_config)?;
        let scenes = Self::load_scenes(scenes_config)?;

        if verbose {
            println!("{} Connected to MQTT broker: {}", "✅".green(), broker);
            println!("{} Loaded {} devices", "📱".blue(), devices.len());
            println!("{} Loaded {} scenes", "🎨".purple(), scenes.len());
            if hue_client.is_some() {
                println!("{} Hue Bridge connected", "💡".yellow());
            }
            if sync_box_client.is_some() {
                println!("{} Sync Box connected", "📺".yellow());
            }
        }

        Ok(Self {
            mqtt_client: mqtt_client_clone,
            hue_client,
            sync_box_client,
            devices,
            scenes,
            verbose,
            base_topic,
            client_ip,
            trigger_type,
            trigger_name,
            correlation_id,
        })
    }

    fn handle_hue_bridge(&self, action: HueBridgeAction) -> Result<()> {
        let hc = self.hue_client.as_ref()
            .context("Hue bridge not configured")?;

        match action {
            HueBridgeAction::Lights => {
                let v = hc.get_raw("/lights")?;
                println!("{}", serde_json::to_string_pretty(&v)?);
            }
            HueBridgeAction::LightRaw { id } => {
                let v = hc.get_raw(&format!("/lights/{}", id))?;
                println!("{}", serde_json::to_string_pretty(&v)?);
            }
            HueBridgeAction::LightInfo { name } => {
                let device = self.find_device(&name)?;
                let hue_id = device.hue_id
                    .ok_or_else(|| anyhow::anyhow!("Device '{}' has no hue_id", name))?;
                println!("{} Device:", "📱".blue());
                println!("  friendly_name: {}", device.friendly_name);
                println!("  hue_id:        {}", hue_id);
                println!("  room:          {}", device.room);
                println!("  type:          {}", device.device_type);
                println!("{} Bridge state:", "💡".yellow());
                let v = hc.get_raw(&format!("/lights/{}", hue_id))?;
                println!("{}", serde_json::to_string_pretty(&v)?);
            }
            HueBridgeAction::Scenes => {
                let v = hc.get_raw("/scenes")?;
                println!("{}", serde_json::to_string_pretty(&v)?);
            }
            HueBridgeAction::Groups => {
                let v = hc.get_raw("/groups")?;
                println!("{}", serde_json::to_string_pretty(&v)?);
            }
            HueBridgeAction::Scene { id } => {
                hc.put_raw("/groups/0/action", serde_json::json!({"scene": id}))?;
                println!("{} Activated bridge scene {}", "🎬".green(), id);
            }
            HueBridgeAction::Group { id, action } => {
                let payload = match action {
                    HueGroupAction::On  => serde_json::json!({"on": true}),
                    HueGroupAction::Off => serde_json::json!({"on": false}),
                    HueGroupAction::Bri { value } => {
                        if value > 254 { anyhow::bail!("bri must be 0-254"); }
                        serde_json::json!({"bri": value})
                    }
                };
                hc.put_raw(&format!("/groups/{}/action", id), payload)?;
                println!("{} Group {} updated", "💡".green(), id);
            }
        }
        Ok(())
    }

    fn handle_hue_sync(&self, action: HueSyncAction) -> Result<()> {
        let sc = self.sync_box_client.as_ref()
            .context("Sync Box not configured")?;

        match action {
            HueSyncAction::On => {
                sc.put("/execution", serde_json::json!({"syncActive": true}))?;
                println!("{} Sync ON", "📺".green());
            }
            HueSyncAction::Off => {
                sc.put("/execution", serde_json::json!({"syncActive": false}))?;
                println!("{} Sync OFF", "📺".green());
            }
            HueSyncAction::Toggle => {
                let cur = sc.get("/execution")?;
                let is_on = cur.get("syncActive").and_then(|v| v.as_bool()).unwrap_or(false);
                sc.put("/execution", serde_json::json!({"syncActive": !is_on}))?;
                println!("{} Sync {}", "📺".green(), if is_on { "OFF" } else { "ON" });
            }
            HueSyncAction::Status => {
                let v = sc.get("/execution")?;
                println!("{}", serde_json::to_string_pretty(&v)?);
            }
            HueSyncAction::Mode { mode } => {
                let m = match mode {
                    SyncMode::Video => "video",
                    SyncMode::Music => "music",
                    SyncMode::Game  => "game",
                };
                sc.put("/execution", serde_json::json!({"mode": m}))?;
                println!("{} Sync mode: {}", "📺".green(), m);
            }
            HueSyncAction::Intensity { level } => {
                let cur = sc.get("/execution")?;
                let mode = cur.get("mode").and_then(|v| v.as_str()).unwrap_or("video");
                let lvl = match level {
                    SyncIntensity::Subtle   => "subtle",
                    SyncIntensity::Moderate => "moderate",
                    SyncIntensity::High     => "high",
                    SyncIntensity::Intense  => "intense",
                };
                sc.put("/execution",
                    serde_json::json!({ mode: {"intensity": lvl} }))?;
                println!("{} Sync intensity ({}): {}", "📺".green(), mode, lvl);
            }
            HueSyncAction::Brightness { value } => {
                if value > 100 { anyhow::bail!("brightness must be 0-100"); }
                sc.put("/execution", serde_json::json!({"brightness": value}))?;
                println!("{} Sync brightness: {}", "📺".green(), value);
            }
            HueSyncAction::HdmiInput { input } => {
                if !(1..=4).contains(&input) { anyhow::bail!("hdmi input must be 1-4"); }
                sc.put("/execution",
                    serde_json::json!({"hdmiSource": format!("input{}", input)}))?;
                println!("{} HDMI input: {}", "📺".green(), input);
            }
            HueSyncAction::EntertainmentArea { id } => {
                sc.put("/execution", serde_json::json!({"hueTarget": id}))?;
                println!("{} Entertainment area: {}", "📺".green(), id);
            }
        }
        Ok(())
    }

    fn load_devices(config_path: Option<PathBuf>) -> Result<HashMap<String, DeviceConfig>> {
        let config_path = config_path.ok_or_else(|| anyhow::anyhow!("No devices config provided"))?;

        if !config_path.exists() {
            println!("{} No devices config found, using empty list", "⚠️".yellow());
            return Ok(HashMap::new());
        }

        let devices_json = fs::read_to_string(config_path)
            .context("Failed to read devices config file")?;

        let devices: HashMap<String, DeviceConfig> = serde_json::from_str(&devices_json)
            .map_err(|e| anyhow::anyhow!("Failed to parse devices JSON: {}", e))?;

        Ok(devices)
    }

    fn load_scenes(config_path: Option<PathBuf>) -> Result<HashMap<String, SceneConfig>> {
        let config_path = config_path.ok_or_else(|| anyhow::anyhow!("No scenes config provided"))?;

        if !config_path.exists() {
            println!("{} No scenes config found, using empty list", "⚠️".yellow());
            return Ok(HashMap::new());
        }

        let scenes_json = fs::read_to_string(config_path)
            .context("Failed to read scenes config file")?;

        let scenes: HashMap<String, SceneConfig> = serde_json::from_str(&scenes_json)
            .map_err(|e| anyhow::anyhow!("Failed to parse scenes JSON: {}", e))?;

        Ok(scenes)
    }

    fn publish_message(&mut self, topic: &str, payload: &str) -> Result<()> {
        let json: serde_json::Value = serde_json::from_str(payload)
            .unwrap_or_else(|_| serde_json::Value::String(payload.to_string()));
        self.publish_mqtt(topic, json)
    }

    fn control_blinds(&mut self, direction: &str) -> Result<()> {
        let position = match direction.to_lowercase().as_str() {
            "up" | "open"   => 100,
            "down" | "close" => 0,
            _ => anyhow::bail!("Direction must be 'up' or 'down'"),
        };

        let blind_names: Vec<String> = self.devices.values()
            .filter(|d| d.device_type == "blind")
            .map(|d| d.friendly_name.clone())
            .collect();

        if blind_names.is_empty() {
            println!("🦆 No blinds configured.");
            return Ok(());
        }

        println!("Controlling {} blinds: {}…", blind_names.len(), direction);
        for name in &blind_names {
            let topic = format!("{}/{}/set", self.base_topic, name);
            let payload = serde_json::json!({ "position": position });
            self.publish_mqtt(&topic, payload)?;
            std::thread::sleep(Duration::from_millis(50));
        }
        Ok(())
    }

    fn color_name_to_hue_sat(&self, color_name: &str) -> Result<(u16, u8)> {
        let mut rng = rand::thread_rng();

        match color_name.to_lowercase().as_str() {
            "red" => Ok((rng.gen_range(0..6000), 254)),
            "orange" => Ok((rng.gen_range(6000..10000), 254)),
            "yellow" => Ok((rng.gen_range(10000..15000), 254)),
            "green" => Ok((rng.gen_range(20000..30000), 254)),
            "cyan" => Ok((rng.gen_range(30000..36000), 254)),
            "blue" => Ok((rng.gen_range(45000..50000), 254)),
            "purple" => Ok((rng.gen_range(50000..56000), 254)),
            "pink" => Ok((rng.gen_range(56000..62000), 150)),
            "magenta" => Ok((rng.gen_range(58000..65535), 254)),
            "white" => Ok((rng.gen_range(0..65535), 30)),
            "gray" | "grey" => Ok((rng.gen_range(0..65535), 60)),
            "black" => Ok((rng.gen_range(0..65535), 0)),
            "random" => Ok((rng.gen_range(0..65535), rng.gen_range(0..254))),
            _ => anyhow::bail!("Unknown color: {}", color_name),
        }
    }

    fn hex_to_xy(&self, hex: &str) -> Result<(f32, f32)> {
        let hex = hex.trim_start_matches('#');
        if hex.len() != 6 {
            anyhow::bail!("Invalid hex color: {}", hex);
        }

        let r = u8::from_str_radix(&hex[0..2], 16)? as f32 / 255.0;
        let g = u8::from_str_radix(&hex[2..4], 16)? as f32 / 255.0;
        let b = u8::from_str_radix(&hex[4..6], 16)? as f32 / 255.0;

        let r = if r > 0.04045 {
            ((r + 0.055) / 1.055).powf(2.4)
        } else {
            r / 12.92
        };

        let g = if g > 0.04045 {
            ((g + 0.055) / 1.055).powf(2.4)
        } else { g / 12.92 };

        let b = if b > 0.04045 {
            ((b + 0.055) / 1.055).powf(2.4)
        } else { b / 12.92 };

        let x = r * 0.649926 + g * 0.103455 + b * 0.197109;
        let y = r * 0.234327 + g * 0.743075 + b * 0.022598;
        let z = r * 0.000000 + g * 0.053077 + b * 1.035763;

        let sum = x + y + z;
        if sum == 0.0 {
            Ok((0.5, 0.4))
        } else { Ok((x / sum, y / sum)) }
    }

    fn color_name_to_hex(&self, color_name: &str) -> Result<String> {
        let hex = match color_name.to_lowercase().as_str() {
            "red" => "#FF0000".to_string(),
            "green" => "#00FF00".to_string(),
            "blue" => "#0000FF".to_string(),
            "yellow" => "#FFFF00".to_string(),
            "orange" => "#FFA500".to_string(),
            "purple" => "#800080".to_string(),
            "pink" => "#FFC0CB".to_string(),
            "white" => "#FFFFFF".to_string(),
            "black" => "#000000".to_string(),
            "gray" | "grey" => "#808080".to_string(),
            "brown" => "#A52A2A".to_string(),
            "cyan" => "#00FFFF".to_string(),
            "magenta" => "#FF00FF".to_string(),
            "turquoise" => "#40E0D0".to_string(),
            "teal" => "#008080".to_string(),
            "lime" => "#00FF00".to_string(),
            "maroon" => "#800000".to_string(),
            "olive" => "#808000".to_string(),
            "navy" => "#000080".to_string(),
            "lavender" => "#E6E6FA".to_string(),
            "coral" => "#FF7F50".to_string(),
            "gold" => "#FFD700".to_string(),
            "silver" => "#C0C0C0".to_string(),
            "random" => {
                let mut rng = rand::thread_rng();
                format!("#{:06X}", rng.gen_range(0..0xFFFFFF))
            }
            _ if color_name.starts_with('#') && color_name.len() == 7 => {
                return Ok(color_name.to_string());
            }
            _ => anyhow::bail!("Unknown color: {}", color_name),
        };

        Ok(hex)
    }

    fn hue_state_to_zigbee(raw: &serde_json::Value) -> serde_json::Value {
        let state = raw.get("state").cloned().unwrap_or(serde_json::json!({}));
        let mut out = serde_json::Map::new();

        if let Some(on) = state.get("on").and_then(|v| v.as_bool()) {
            out.insert("state".into(),
                serde_json::Value::String(if on { "ON" } else { "OFF" }.into()));
        }
        if let Some(bri) = state.get("bri").and_then(|v| v.as_u64()) {
            out.insert("brightness".into(), serde_json::Value::Number(bri.into()));
        }
        if let Some(reachable) = state.get("reachable").and_then(|v| v.as_bool()) {
            out.insert("reachable".into(), serde_json::Value::Bool(reachable));
        }
        if let Some(xy) = state.get("xy").and_then(|v| v.as_array()) {
            if xy.len() == 2 {
                if let (Some(x), Some(y)) = (xy[0].as_f64(), xy[1].as_f64()) {
                    out.insert("color".into(), serde_json::json!({"x": x, "y": y}));
                    out.insert("color_mode".into(),
                        serde_json::Value::String("xy".into()));
                }
            }
        }
        if let Some(ct) = state.get("ct").and_then(|v| v.as_u64()) {
            out.insert("color_temp".into(), serde_json::Value::Number(ct.into()));
        }
        if let Some(hue) = state.get("hue").and_then(|v| v.as_u64()) {
            out.insert("hue".into(), serde_json::Value::Number(hue.into()));
        }
        if let Some(sat) = state.get("sat").and_then(|v| v.as_u64()) {
            out.insert("saturation".into(), serde_json::Value::Number(sat.into()));
        }

        serde_json::Value::Object(out)
    }

    fn sync_hue_to_mqtt(&mut self, device: &DeviceConfig, hue_id: u16) -> Result<()> {
        let flat = {
            let hc = self.hue_client.as_ref()
                .context("Hue client not initialized")?;
            let raw = hc.get_light_state(hue_id)?;
            Self::hue_state_to_zigbee(&raw)
        };

        let topic = format!("{}/{}", self.base_topic, device.friendly_name);

        if self.verbose {
            println!("{} Hue -> MQTT {} -> {}", "🔁".cyan(), topic.blue(), flat.to_string().yellow());
        }

        self.publish_mqtt(&topic, flat)
    }

    fn publish_mqtt(&mut self, topic: &str, payload: serde_json::Value) -> Result<()> {
        let payload = mqtt_payload_with_metadata(
            payload,
            self.client_ip.as_deref(),
            &self.trigger_type,
            &self.trigger_name,
            &self.correlation_id,
        )?;
        let payload_str = serde_json::to_string(&payload)?;

        if self.verbose {
            println!("{} {} → {}", "🦆 MQTT".cyan(), topic.blue(), payload_str.yellow());
        }

        self.mqtt_client
            .publish(topic, QoS::AtMostOnce, false, payload_str)
            .map_err(|e| anyhow::anyhow!("Failed to publish MQTT message: {}", e))?;

        std::thread::sleep(Duration::from_millis(50));
        Ok(())
    }

    fn find_device(&self, query: &str) -> Result<DeviceConfig> {
        let query_lower = query.to_lowercase();

        for device in self.devices.values() {
            if device.friendly_name.to_lowercase() == query_lower {
                return Ok(device.clone());
            }
        }

        for device in self.devices.values() {
            for alias in &device.aliases {
                if alias.to_lowercase() == query_lower {
                    return Ok(device.clone());
                }
            }
        }

        for device in self.devices.values() {
            let fn_lower = device.friendly_name.to_lowercase();
            if fn_lower.contains(&query_lower) || query_lower.contains(&fn_lower) {
                return Ok(device.clone());
            }
        }

        for device in self.devices.values() {
            for alias in &device.aliases {
                let a_lower = alias.to_lowercase();
                if a_lower.contains(&query_lower) || query_lower.contains(&a_lower) {
                    return Ok(device.clone());
                }
            }
        }
        anyhow::bail!("Device not found: {}", query)
    }

    fn resolve_device_name(&self, query: &str) -> Option<String> {
        self.find_device(query).ok().map(|d| d.friendly_name)
    }

    fn is_hue_device(&self, device: &DeviceConfig) -> bool {
        device.hue_id.is_some() && (device.device_type == "light" || device.device_type == "hue_light")
    }

    fn control_device_with_params(
        &mut self,
        device_name: &str,
        state: &DeviceState,
        brightness: Option<u8>,
        color: Option<String>,
        temperature: Option<u16>,
        transition: Option<f32>,
    ) -> Result<()> {
        let device = self.find_device(device_name)?.clone();

        if self.is_hue_device(&device) {
            self.control_hue_device(&device, state, brightness, color, temperature, transition)
        } else {
            self.control_zigbee_device(&device.friendly_name, state, brightness, color, temperature, transition)
        }
    }

    fn control_hue_device(
        &mut self,
        device: &DeviceConfig,
        state: &DeviceState,
        brightness: Option<u8>,
        color: Option<String>,
        temperature: Option<u16>,
        transition: Option<f32>,
    ) -> Result<()> {
        let hue_id = device.hue_id.unwrap();
        let hue_client = self.hue_client.as_ref()
            .context("Hue client not initialized")?;

        let mut payload = serde_json::Map::new();

        match state {
            DeviceState::On => {
                payload.insert("on".to_string(), serde_json::Value::Bool(true));

                if let Some(bri) = brightness {
                    if !(1..=100).contains(&bri) {
                        anyhow::bail!("Brightness must be between 1-100");
                    }
                    let hue_bri = (bri as f32 * 2.54).round() as u8;
                    if hue_bri > 0 {
                        payload.insert("bri".to_string(), serde_json::Value::Number(hue_bri.into()));
                    }
                }

                if let Some(color_val) = &color {
                    if let Some(temp_val) = temperature {
                        payload.insert("ct".to_string(), serde_json::Value::Number(temp_val.into()));
                    } else {
                        let hex = self.color_name_to_hex(color_val)?;
                        let (hue, sat) = if color_val == "white" {
                            (0, 0)
                        } else if color_val == "random" {
                            let mut rng = rand::thread_rng();
                            (rng.gen_range(0..65535), rng.gen_range(0..254))
                        } else if let Ok((h, s)) = self.color_name_to_hue_sat(color_val) {
                            (h, s)
                        } else {
                            let xy = self.hex_to_xy(&hex)?;
                            payload.insert("xy".to_string(), serde_json::json!([xy.0, xy.1]));
                            (0, 0)
                        };

                        if hue > 0 || sat > 0 {
                            payload.insert("hue".to_string(), serde_json::Value::Number(hue.into()));
                            payload.insert("sat".to_string(), serde_json::Value::Number(sat.into()));
                        }
                    }
                } else if let Some(temp_val) = temperature {
                    payload.insert("ct".to_string(), serde_json::Value::Number(temp_val.into()));
                }

                if let Some(trans) = transition {
                    let trans_time = (trans * 10.0).round() as u16;
                    payload.insert("transitiontime".to_string(), serde_json::Value::Number(trans_time.into()));
                }
            }
            DeviceState::Off => {
                payload.insert("on".to_string(), serde_json::Value::Bool(false));
            }
            DeviceState::Toggle => {
                let current = hue_client.get_light_state(hue_id)?;
                let is_on = current.get("state")
                    .and_then(|s| s.get("on"))
                    .and_then(|o| o.as_bool())
                    .unwrap_or(false);

                payload.insert("on".to_string(), serde_json::Value::Bool(!is_on));
            }
        }

        let payload_json = serde_json::Value::Object(payload);

        if self.verbose {
            println!("{} Hue Light {} (ID: {}) → {}", "💡".yellow(),
                device.friendly_name, hue_id, payload_json.to_string());
        }

        hue_client.set_light_state(hue_id, payload_json)?;

        let device_clone = device.clone();
        drop(hue_client);
        self.sync_hue_to_mqtt(&device_clone, hue_id)
    }

    fn control_zigbee_device(
        &mut self,
        device_name: &str,
        state: &DeviceState,
        brightness: Option<u8>,
        color: Option<String>,
        temperature: Option<u16>,
        transition: Option<f32>,
    ) -> Result<()> {
        let mut payload = serde_json::Map::new();

        match state {
            DeviceState::On => {
                payload.insert("state".to_string(), "ON".into());

                if let Some(bri) = brightness {
                    if !(1..=100).contains(&bri) {
                        anyhow::bail!("Brightness must be between 1-100");
                    }
                    let mqtt_bri = (bri as f32 * 2.54).round() as u8;
                    payload.insert("brightness".to_string(), mqtt_bri.into());
                }

                if let Some(color_val) = &color {
                    let hex = self.color_name_to_hex(color_val)?;
                    payload.insert("color".to_string(),
                        serde_json::json!({"hex": hex}));
                }

                if let Some(temp_val) = temperature {
                    payload.insert("color_temp".to_string(), temp_val.into());
                }

                if let Some(trans) = transition {
                    payload.insert("transition".to_string(), trans.into());
                }
            }
            DeviceState::Off => {
                payload.insert("state".to_string(), "OFF".into());
            }
            DeviceState::Toggle => {
                payload.insert("state".to_string(), "TOGGLE".into());
            }
        }

        let topic = format!("{}/{}/set", self.base_topic, device_name);
        self.publish_mqtt(&topic, serde_json::Value::Object(payload))
    }

    fn control_device_with_json(
        &mut self,
        device_name: &str,
        json_str: &str,
        backend_type: &BackendType,
    ) -> Result<()> {
        let device = self.find_device(device_name)?.clone();
        let payload: serde_json::Value = serde_json::from_str(json_str)
            .context("Failed to parse JSON")?;

        match backend_type {
            BackendType::Auto => {
                if self.is_hue_device(&device) {
                    self.control_hue_with_json(&device, payload)
                } else {
                    self.control_zigbee_with_json(&device.friendly_name, payload)
                }
            }
            BackendType::Zigbee => {
                self.control_zigbee_with_json(&device.friendly_name, payload)
            }
            BackendType::Hue => {
                self.control_hue_with_json(&device, payload)
            }
        }
    }

    fn control_hue_with_json(&mut self, device: &DeviceConfig, payload: serde_json::Value) -> Result<()> {
        let hue_id = device.hue_id.unwrap();
        let hue_client = self.hue_client.as_ref()
            .context("Hue client not initialized")?;

        if self.verbose {
            println!("{} Hue Light {} (ID: {}) → {}", "💡".yellow(),
                device.friendly_name, hue_id, payload.to_string());
        }

        hue_client.set_light_state(hue_id, payload)?;

        let device_clone = device.clone();
        drop(hue_client);
        self.sync_hue_to_mqtt(&device_clone, hue_id)
    }

    fn control_zigbee_with_json(&mut self, device_name: &str, payload: serde_json::Value) -> Result<()> {
        let topic = format!("{}/{}/set", self.base_topic, device_name);
        self.publish_mqtt(&topic, payload)
    }

    fn control_room(
        &mut self,
        room_name: &str,
        state: &DeviceState,
        brightness: Option<u8>,
        color: Option<String>,
        temperature: Option<u16>,
    ) -> Result<()> {
        let device_names: Vec<String> = self.devices
            .values()
            .filter(|d| d.room.to_lowercase() == room_name.to_lowercase() &&
                      (d.device_type == "light" || d.device_type == "hue_light"))
            .map(|d| d.friendly_name.clone())
            .collect();

        if device_names.is_empty() {
            anyhow::bail!("No lights found in room: {}", room_name);
        }

        println!("{} Controlling {} lights in {}",
            "💡".green(), device_names.len(), room_name.bold());

        for device_name in device_names {
            self.control_device_with_params(
                &device_name,
                state,
                brightness,
                color.clone(),
                temperature,
                None,
            )?;
            std::thread::sleep(Duration::from_millis(50));
        }
        Ok(())
    }

    fn resolve_scene_name(&self, input: &str) -> Option<String> {
        if self.scenes.contains_key(input) {
            return Some(input.to_string());
        }

        let needle = input.to_lowercase();
        for name in self.scenes.keys() { if name.to_lowercase() == needle { return Some(name.clone()); } }

        for (name, scene) in &self.scenes {
            if let Some(f) = &scene.friendly_name {
                if f.to_lowercase() == needle { return Some(name.clone()); }
            }
        }

        for (name, scene) in &self.scenes {
            if scene.aliases.iter().any(|a| a.to_lowercase() == needle) { return Some(name.clone()); }
        }

        for (name, scene) in &self.scenes {
            let n = name.to_lowercase();
            if n.contains(&needle) || needle.contains(&n) {
                return Some(name.clone());
            }
            if let Some(f) = &scene.friendly_name {
                let fl = f.to_lowercase();
                if fl.contains(&needle) || needle.contains(&fl) { return Some(name.clone()); }
            }
            for alias in &scene.aliases {
                let a = alias.to_lowercase();
                if a.contains(&needle) || needle.contains(&a) { return Some(name.clone()); }
            }
        }
        None
    }

    fn activate_scene(&mut self, scene_name: &str, random: bool, room_filter: Option<&str>) -> Result<()> {
        let scene_to_activate = if random {
            let scene_names: Vec<String> = self.scenes.keys().cloned().collect();
            if scene_names.is_empty() {
                anyhow::bail!("No scenes configured");
            }
            let mut rng = rand::thread_rng();
            scene_names.choose(&mut rng).unwrap().clone()
        } else {
            self.resolve_scene_name(scene_name)
                .unwrap_or_else(|| scene_name.to_string())
        };

        self.trigger_type = "scene".to_string();
        self.trigger_name = scene_to_activate.clone();
        if std::env::var_os("ZIGDUCK_CORRELATION_ID").is_none() {
            self.correlation_id = format!("cli-scene-{}-{}", std::process::id(), SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_millis()).unwrap_or_default());
        }

        println!("{} Activating scene: {}", "🎨".purple(), scene_to_activate.bold());

        let scene = self.scenes
            .get(&scene_to_activate)
            .context(format!("Scene not found: {}", scene_to_activate))?;

        let devices: Vec<(String, serde_json::Value)> = scene.devices
            .iter()
            .filter(|(device_name, _)| {
                if let Some(room) = room_filter {
                    self.devices.get(*device_name)
                        .map(|d| d.room.eq_ignore_ascii_case(room))
                        .unwrap_or(false)
                } else {
                    true
                }
            })
            .map(|(k, v)| (k.clone(), v.clone()))
            .collect();

        if devices.is_empty() {
            let msg = if let Some(room) = room_filter {
                format!("No devices in scene '{}' match room '{}'", scene_to_activate, room)
            } else {
                format!("No devices found in scene: {}", scene_to_activate)
            };
            anyhow::bail!("{}", msg);
        }

        if self.verbose {
            println!("{} Scene '{}' has {} devices (filtered to {})",
                "🔍".cyan(), scene_to_activate, scene.devices.len(), devices.len());
        }

        let mut hue_count = 0;
        let mut zigbee_count = 0;

        for (device_name, settings) in devices {
            if let Ok(device) = self.find_device(&device_name) {
                if self.is_hue_device(&device) {
                    let hue_id = device.hue_id.unwrap();
                    let hue_payload = self.convert_to_hue_payload(&settings)?;

                    let applied = if let Some(hue_client) = &self.hue_client {
                        if self.verbose {
                            println!("{} Hue {} (ID: {}) → {}", "💡".yellow(),
                                device_name, hue_id, hue_payload.to_string());
                        }
                        hue_client.set_light_state(hue_id, hue_payload)?;
                        true
                    } else {
                        println!("{} Skipping Hue device {}: Hue client not initialized", "⚠️".yellow(), device_name);
                        false
                    };

                    if applied {
                        let device_clone = device.clone();
                        self.sync_hue_to_mqtt(&device_clone, hue_id)?;
                        hue_count += 1;
                    }
                } else {
                    let topic = format!("{}/{}/set", self.base_topic, device_name);
                    if self.verbose {
                        println!("{} MQTT {} → {}", "🦆".cyan(), topic, settings.to_string());
                    }
                    self.publish_mqtt(&topic, settings)?;
                    zigbee_count += 1;
                }
            } else {
                println!("{} Device {} not found", "⚠️".yellow(), device_name);
            }

            std::thread::sleep(Duration::from_millis(10));
        }

        println!("{} Scene '{}' activated ({} Hue, {} Zigbee)",
            "✅".green(), scene_to_activate, hue_count, zigbee_count);
        Ok(())
    }

    fn convert_to_hue_payload(&self, settings: &serde_json::Value) -> Result<serde_json::Value> {
        let mut payload = serde_json::Map::new();

        if let Some(state) = settings.get("state").and_then(|s| s.as_str()) {
            payload.insert("on".to_string(), serde_json::Value::Bool(state == "ON"));
        } else {
            payload.insert("on".to_string(), serde_json::Value::Bool(true));
        }

        if let Some(brightness) = settings.get("brightness") {
            if let Some(bri) = brightness.as_u64() {
                let hue_bri = (bri as f32).min(254.0) as u8;
                if hue_bri > 0 {
                    payload.insert("bri".to_string(), serde_json::Value::Number(hue_bri.into()));
                }
            } else if let Some(bri) = brightness.as_f64() {
                let hue_bri = (bri as f32).min(254.0) as u8;
                if hue_bri > 0 {
                    payload.insert("bri".to_string(), serde_json::Value::Number(hue_bri.into()));
                }
            }
        }

        if let Some(color_obj) = settings.get("color") {
            if let Some(xy_array) = color_obj.get("xy") {
                if let Some(xy) = xy_array.as_array() {
                    if xy.len() == 2 {
                        payload.insert("xy".to_string(), serde_json::json!(xy));
                    }
                }
            }
        }

        if let Some(temp) = settings.get("color_temp") {
            if let Some(ct) = temp.as_u64() {
                let hue_ct = if ct > 500 { 500 } else if ct < 153 { 153 } else { ct as u16 };
                payload.insert("ct".to_string(), serde_json::Value::Number(hue_ct.into()));
            }
        }

        if let Some(transition) = settings.get("transition") {
            if let Some(t) = transition.as_f64() {
                let trans_time = (t * 10.0).round() as u16;
                payload.insert("transitiontime".to_string(), serde_json::Value::Number(trans_time.into()));
            } else if let Some(t) = transition.as_u64() {
                let trans_time = (t as f64 * 10.0).round() as u16;
                payload.insert("transitiontime".to_string(), serde_json::Value::Number(trans_time.into()));
            }
        }

        Ok(serde_json::Value::Object(payload))
    }

    fn enter_pairing_mode(&mut self, duration: u16, watch: bool) -> Result<()> {
        println!("{} Entering pairing mode for {} seconds...", "📡".blue(), duration);

        let enable_payload = serde_json::json!({
            "value": true,
            "time": duration
        });

        let pairing_topic = format!("{}/bridge/request/permit_join", self.base_topic);
        self.publish_mqtt(&pairing_topic, enable_payload)?;

        if watch {
            println!("{} Watching for new devices...", "👀".cyan());
            println!("{} Put your device in pairing mode now!", "👉".yellow());
            std::thread::sleep(Duration::from_secs(duration as u64));
        } else {
            println!("{} Pairing mode active for {} seconds", "⏰".yellow(), duration);
            std::thread::sleep(Duration::from_secs(duration as u64));
        }

        let disable_payload = serde_json::json!({
            "value": false
        });

        self.publish_mqtt(&pairing_topic, disable_payload)?;

        println!("{} Pairing mode finished", "✅".green());
        Ok(())
    }

    fn control_all_lights(&mut self, state: &DeviceState, brightness: Option<u8>, color: Option<String>) -> Result<()> {
        let device_names: Vec<String> = self.devices
            .values()
            .filter(|d| d.device_type == "light" || d.device_type == "hue_light")
            .map(|d| d.friendly_name.clone())
            .collect();

        println!("{} Controlling {} lights", "💡".green(), device_names.len());

        for device_name in device_names {
            self.control_device_with_params(
                &device_name,
                state,
                brightness,
                color.clone(),
                None,
                None,
            )?;
            std::thread::sleep(Duration::from_millis(50));
        }
        Ok(())
    }

    fn cheap_mode(&mut self, room: &str, delay: u64) -> Result<()> {
        println!("{} Energy saving mode for {} ({} seconds delay)",
            "💰".green(), room, delay);

        self.control_room(room, &DeviceState::On, Some(50), None, None)?;

        println!("{} Lights on, will turn off in {} seconds...", "⏰".yellow(), delay);

        std::thread::sleep(Duration::from_secs(delay));

        self.control_room(room, &DeviceState::Off, None, None, None)?;
        println!("{} Lights turned off for energy saving", "✅".green());

        Ok(())
    }

    fn list_items(&self, what: &ListType, json: bool) -> Result<()> {
        match what {
            ListType::Devices => {
                let devices_list: Vec<_> = self.devices.values().collect();
                if json {
                    println!("{}", serde_json::to_string_pretty(&devices_list)?);
                } else {
                    println!("\n{} All Devices ({} total):", "📱".blue(), devices_list.len());
                    for device in devices_list {
                        let hue_info = if device.hue_id.is_some() {
                            format!(" [Hue ID: {}]", device.hue_id.unwrap())
                        } else {
                            "".to_string()
                        };
                        println!("  • {} [{}]{}{}",
                            device.friendly_name.bold(),
                            device.room,
                            hue_info,
                            if device.supports_color.unwrap_or(false) { " 🎨" } else { "" });
                    }
                }
            }
            ListType::Rooms => {
                let mut rooms = std::collections::HashMap::new();
                for device in self.devices.values() {
                    *rooms.entry(&device.room).or_insert(0) += 1;
                }

                if json {
                    println!("{}", serde_json::to_string_pretty(&rooms)?);
                } else {
                    println!("\n{} Rooms ({} total):", "🏠".blue(), rooms.len());
                    for (room, count) in rooms {
                        println!("  • {} ({} devices)", room.bold(), count);
                    }
                }
            }
            ListType::Scenes => {
                if json {
                    println!("{}", serde_json::to_string_pretty(&self.scenes)?);
                } else {
                    println!("\n{} Scenes ({} total):", "🎨".purple(), self.scenes.len());
                    for (scene_name, scene) in &self.scenes {
                        let friendly_name = scene.friendly_name
                            .as_deref()
                            .unwrap_or(scene_name);
                        println!("  • {} ({} devices)", friendly_name.bold(), scene.devices.len());
                    }
                }
            }
            ListType::Lights => {
                let lights: Vec<_> = self.devices.values()
                    .filter(|d| d.device_type == "light" || d.device_type == "hue_light")
                    .collect();

                if json {
                    println!("{}", serde_json::to_string_pretty(&lights)?);
                } else {
                    println!("\n{} Lights ({} total):", "💡".yellow(), lights.len());
                    for light in lights {
                        let hue_info = if light.hue_id.is_some() {
                            format!(" [Hue ID: {}]", light.hue_id.unwrap())
                        } else { "".to_string() };
                        println!("  • {} [{}]{}", light.friendly_name.bold(), light.room, hue_info);
                    }
                }
            }
            ListType::Sensors => {
                let sensors: Vec<_> = self.devices.values()
                    .filter(|d| d.device_type.contains("sensor") ||
                               d.device_type.contains("motion") ||
                               d.device_type.contains("contact"))
                    .collect();

                if json {
                    println!("{}", serde_json::to_string_pretty(&sensors)?);
                } else {
                    println!("\n{} Sensors ({} total):", "📡".cyan(), sensors.len());
                    for sensor in sensors {
                        println!("  • {} [{}]", sensor.friendly_name.bold(), sensor.room);
                    }
                }
            }
        }

        Ok(())
    }
}




enum ApiMethod { Get, Post }

fn api_call(
    api_url: &str,
    password: &str,
    method: ApiMethod,
    path: &str,
    params: &[(&str, String)],
) -> Result<()> {
    let client = HttpClient::new();
    let url = format!("{}{}", api_url, path);
    let req = match method {
        ApiMethod::Get  => client.get(&url),
        ApiMethod::Post => client.post(&url),
    };
    let mut req = req
        .query(params)
        .header("Authorization", format!("Bearer {}", password));
    if let Ok(client_ip) = std::env::var("ZIGDUCK_CLIENT_IP") {
        if !client_ip.is_empty() {
            req = req.header("X-Zigduck-Client-IP", client_ip);
        }
    }
    let resp = req
        .send()
        .context("Failed to reach API")?;
    if !resp.status().is_success() {
        anyhow::bail!("API error: {}", resp.status());
    }
    let body: serde_json::Value = resp.json()?;
    println!("{}", serde_json::to_string_pretty(&body)?);
    Ok(())
}




fn api_list_timers(api_url: &str, password: &str) -> Result<()> {
    api_call(api_url, password, ApiMethod::Get, "/timers", &[])
}

fn api_set_timer(
    api_url: &str,
    password: &str,
    hours: u32,
    minutes: u32,
    seconds: u32,
    topic: &str,
    payload: &str,
    name: Option<&str>,
) -> Result<()> {
    let mut params = vec![
        ("hours", hours.to_string()),
        ("minutes", minutes.to_string()),
        ("seconds", seconds.to_string()),
        ("topic", topic.to_string()),
        ("payload", payload.to_string()),
    ];
    if let Some(n) = name {
        params.push(("name", n.to_string()));
    }
    api_call(api_url, password, ApiMethod::Post, "/timers/set", &params)
}

fn api_pause_timer(api_url: &str, password: &str, id: u64) -> Result<()> {
    api_call(api_url, password, ApiMethod::Post, "/timers/pause",
             &[("id", id.to_string())])
}

fn api_resume_timer(api_url: &str, password: &str, id: u64) -> Result<()> {
    api_call(api_url, password, ApiMethod::Post, "/timers/resume",
             &[("id", id.to_string())])
}

fn api_cancel_timer(api_url: &str, password: &str, id: u64) -> Result<()> {
    api_call(api_url, password, ApiMethod::Post, "/timers/cancel",
             &[("id", id.to_string())])
}

fn api_list_alarms(api_url: &str, password: &str) -> Result<()> {
    api_call(api_url, password, ApiMethod::Get, "/alarms", &[])
}

fn api_add_alarm(
    api_url: &str,
    password: &str,
    hours: u8,
    minutes: u8,
    name: &str,
    days: Option<&str>,
    topic: &str,
    payload: &str,
) -> Result<()> {
    let mut params = vec![
        ("hours", hours.to_string()),
        ("minutes", minutes.to_string()),
        ("name", name.to_string()),
        ("topic", topic.to_string()),
        ("payload", payload.to_string()),
    ];
    if let Some(d) = days {
        if !d.is_empty() {
            params.push(("days", d.to_string()));
        }
    }
    api_call(api_url, password, ApiMethod::Post, "/alarms/add", &params)
}

fn api_remove_alarm(api_url: &str, password: &str, time: &str, days: Option<&str>) -> Result<()> {
    let mut params = vec![("time", time.to_string())];
    if let Some(d) = days {
        if !d.is_empty() {
            params.push(("days", d.to_string()));
        }
    }
    api_call(api_url, password, ApiMethod::Post, "/alarms/remove", &params)
}

fn api_toggle_alarm(api_url: &str, password: &str, time: &str, days: Option<&str>) -> Result<()> {
    let mut params = vec![("time", time.to_string())];
    if let Some(d) = days {
        if !d.is_empty() {
            params.push(("days", d.to_string()));
        }
    }
    api_call(api_url, password, ApiMethod::Post, "/alarms/toggle", &params)
}

fn api_notify(api_url: &str, password: &str, message: &str, tag: Option<&str>) -> Result<()> {
    let mut params = vec![("message", message.to_string())];
    if let Some(t) = tag {
        if !t.is_empty() {
            params.push(("tag", t.to_string()));
        }
    }
    api_call(api_url, password, ApiMethod::Post, "/notify", &params)
}

fn api_get_notify(api_url: &str, password: &str) -> Result<()> {
    api_call(api_url, password, ApiMethod::Get, "/get-notify", &[])
}

fn api_clear_notify(api_url: &str, password: &str) -> Result<()> {
    api_call(api_url, password, ApiMethod::Post, "/clear-notify", &[])
}

fn api_get_cards(api_url: &str, password: &str) -> Result<()> {
    api_call(api_url, password, ApiMethod::Get, "/cards", &[])
}




fn fetch_state_json(
    api_url: Option<&str>,
    api_password: &str,
    state_file: Option<&Path>,
    verbose: bool,
) -> Result<String> {
    if let Some(path) = state_file {
        return fs::read_to_string(path).context("Failed to read state file");
    }
    if let Some(base_url) = api_url {
        let client = HttpClient::new();
        let url = format!("{}/state", base_url.trim_end_matches('/'));
        if verbose {
            println!("Fetching state from API: {}", url);
        }
        let resp = client
            .get(&url)
            .header("Authorization", format!("Bearer {}", api_password))
            .send()
            .context("Failed to reach API")?;
        if !resp.status().is_success() {
            anyhow::bail!("API returned {}", resp.status());
        }
        return Ok(resp.text()?);
    }
    anyhow::bail!("No state source available (set --api-url or --state-file)")
}





fn fetch_and_print_room_temps(
    api_url: Option<&str>,
    api_password: &str,
    state_file: Option<&Path>,
    controller: &ZigduckController,
    room: &str,
    verbose: bool,
) -> Result<()> {
    let json_str = fetch_state_json(api_url, api_password, state_file, verbose)?;

    let data: HashMap<String, serde_json::Value> =
        serde_json::from_str(&json_str).context("Invalid state JSON")?;

    let room_lower = room.to_lowercase();
    let room_devices: Vec<&String> = controller
        .devices
        .iter()
        .filter(|(_, cfg)| cfg.room.to_lowercase() == room_lower)
        .map(|(name, _)| name)
        .collect();

    if room_devices.is_empty() { anyhow::bail!("No devices configured in room '{}'", room); }
    if verbose { println!("Temperature in {}:", room.bold()); }
    let mut found = false;
    for device_name in room_devices {
        if let Some(props) = data.get(device_name) {
            if let Some(temp_val) = props.get("temperature") {
                let temp = temp_val
                    .as_f64()
                    .or_else(|| temp_val.as_str().and_then(|s| s.parse().ok()));
                if let Some(t) = temp {
                    if verbose {
                        println!("  {}: {:.2}°C", device_name.bold(), t);
                    } else { println!("{:.2}", t); }
                    found = true;
                }
            }
        }
    }
    if !found {
        if verbose {
            println!("  No temperature data available.");
        } else { anyhow::bail!("No temperature data available in room '{}'", room); }
    }
    Ok(())
}

fn fetch_and_print_device_battery(
    api_url: Option<&str>,
    api_password: &str,
    state_file: Option<&Path>,
    controller: &ZigduckController,
    device_name: &str,
    verbose: bool,
) -> Result<()> {
    let json_str = fetch_state_json(api_url, api_password, state_file, verbose)?;

    let data: HashMap<String, serde_json::Value> =
        serde_json::from_str(&json_str).context("Invalid state JSON")?;

    let canonical = controller
        .resolve_device_name(device_name)
        .unwrap_or_else(|| device_name.to_string());

    let props = data
        .get(&canonical)
        .with_context(|| format!("Device '{}' not found in state", canonical))?;

    if let Some(battery_val) = props.get("battery") {
        let battery = battery_val
            .as_f64()
            .or_else(|| battery_val.as_str().and_then(|s| s.parse().ok()));

        if let Some(b) = battery {
            if verbose {
                println!("{}: {:.0}%", canonical.bold(), b);
            } else { println!("{:.0}", b); }
            return Ok(());
        }
    }
    if verbose {
        println!("{} {}: No battery data available", "🪫".yellow(), canonical.bold());
    } else { anyhow::bail!("No battery data available for '{}'", canonical); }
    Ok(())
}

fn fetch_and_print_status_table(
    api_url: Option<&str>,
    api_password: &str,
    state_file: Option<&Path>,
    verbose: bool,
) -> Result<()> {
    let json_str = fetch_state_json(api_url, api_password, state_file, verbose)?;

    let data: HashMap<String, serde_json::Value> =
        serde_json::from_str(&json_str).context("Invalid state JSON")?;

    fn json_to_number(v: &serde_json::Value) -> Option<f64> {
        v.as_f64().or_else(|| v.as_str().and_then(|s| s.parse().ok()))
    }

    let mut rows = Vec::new();

    for (device_name, props) in &data {
        let state_display = if let Some(state) = props.get("state").and_then(|v| v.as_str()) {
            match state {
                "ON" => Some("ON"),
                "OFF" => Some("OFF"),
                _ => None,
            }
        } else if let Some(pos) = props.get("position").and_then(json_to_number) {
            if (pos - 100.0).abs() < f64::EPSILON {
                Some("OPEN")
            } else { None }

        } else if let Some(contact) = props.get("contact") {
            let is_closed = contact
                .as_bool()
                .or_else(|| contact.as_str().map(|s| s.eq_ignore_ascii_case("true")));
            match is_closed {
                Some(true) => Some("CLOSED"),
                Some(false) => Some("OPEN"),
                None => None,
            }
        } else { None };

        let battery_str = props
            .get("battery")
            .and_then(json_to_number)
            .map(|b| {
                let icon = if b > 40.0 { "🔋" } else { "🪫" };
                format!("{} {:.0}%", icon, b)
            })
            .unwrap_or_default();

        let temp_str = props
            .get("temperature")
            .and_then(json_to_number)
            .map(|t| format!("{:.2}°C", t))
            .unwrap_or_default();

        if state_display.is_none() && battery_str.is_empty() && temp_str.is_empty() {
            continue;
        }

        rows.push((
            state_display.unwrap_or("").to_string(),
            device_name.clone(),
            battery_str,
            temp_str,
        ));
    }

    let mut table = Table::new();
    table
        .load_preset(UTF8_FULL)
        .set_content_arrangement(ContentArrangement::Dynamic)
        .set_header(vec![
            Cell::new("State").add_attribute(Attribute::Bold),
            Cell::new("Device").add_attribute(Attribute::Bold),
            Cell::new("Battery").add_attribute(Attribute::Bold),
            Cell::new("Temperature").add_attribute(Attribute::Bold),
        ]);

    for (state, device, battery, temp) in &rows {
        table.add_row(vec![
            Cell::new(state),
            Cell::new(device),
            Cell::new(battery),
            Cell::new(temp),
        ]);
    }

    println!("{table}");
    Ok(())
}




fn mqtt_subscribe(
    broker: &str,
    user: &str,
    password: &str,
    topics: &[String],
    verbose: bool,
) -> Result<()> {
    let mut mqttoptions = MqttOptions::new("zigduck-cli-sub", broker, 1883);
    mqttoptions.set_credentials(user, password);
    mqttoptions.set_keep_alive(Duration::from_secs(5));

    let (mut client, mut connection) = Client::new(mqttoptions, 10);

    for topic in topics {
        client
            .subscribe(topic, QoS::AtMostOnce)
            .map_err(|e| anyhow::anyhow!("Failed to subscribe to '{}': {}", topic, e))?;
        println!("{} Subscribed: {}", "📡".cyan(), topic.blue());
    }
    println!("{} Listening for messages... (Ctrl+C to stop)", "👀".yellow());

    for notification in connection.iter() {
        match notification {
            Ok(rumqttc::Event::Incoming(rumqttc::Packet::Publish(p))) => {
                let payload = String::from_utf8_lossy(&p.payload);
                if verbose {
                    println!("{} {}", p.topic.blue().bold(), payload.yellow());
                } else { println!("{}", payload); }
            }
            Ok(rumqttc::Event::Incoming(rumqttc::Packet::ConnAck(_))) => {
                if verbose { println!("{} MQTT connected", "✅".green()); }
            }
            Ok(_) => {}
            Err(e) => {
                eprintln!("{} MQTT error: {}", "❌".red(), e);
                break;
            }
        }
    }
    Ok(())
}



fn print_version() {
    println!("zigduck version {}", env!("CARGO_PKG_VERSION"));
    println!("Copyright (C) 2026 QuackHack-McBlindy.com");
    println!("License MIT.");
    println!("This is free software: you are free to change it.");
    println!("There is NO WARRANTY, to the extent permitted by law.");
}

fn parse_state(
    state_str: &str,
    brightness: &mut Option<u8>,
    color: &mut Option<String>,
) -> Result<DeviceState> {
    match state_str.to_lowercase().as_str() {
        "on" => Ok(DeviceState::On),
        "off" => Ok(DeviceState::Off),
        "toggle" => Ok(DeviceState::Toggle),
        "max" => {
            if brightness.is_none() {
                *brightness = Some(100);
            }
            if color.is_none() {
                *color = Some("white".to_string());
            }
            Ok(DeviceState::On)
        }
        "dark" => Ok(DeviceState::Off),
        _ => anyhow::bail!("Invalid state: {}. Must be on/off/toggle/max/dark", state_str),
    }
}

fn all_lights_enabled(val: &Option<String>) -> bool {
    match val {
        None => false,
        Some(s) => {
            let s = s.to_lowercase();
            !(s == "false" || s == "0" || s == "no" || s == "off")
        }
    }
}



fn main() -> Result<()> {
    if std::env::args().any(|a| a == "--version" || a == "-V") {
        print_version();
        return Ok(());
    }

    let debug = std::env::var("DEBUG").is_ok();
    if debug { std::env::set_var("DT_LOG_LEVEL", "DEBUG"); }
    dt_setup(None, None);
    dt_debug!("Started zigduck-cli!");

    let mut cli = Cli::parse();


    let default_config_path = PathBuf::from("/etc/zigduck/config.json");
    let config: Option<CliConfig> = if default_config_path.exists() {
        match fs::read_to_string(&default_config_path) {
            Ok(content) => serde_json::from_str(&content).ok(),
            Err(_) => None,
        }
    } else { None };

    if let Some(cfg) = &config {
        if cli.broker == "127.0.0.1" && std::env::var("MQTT_BROKER").is_err() {
            if let Some(mosq) = &cfg.mosquitto {
                cli.broker = mosq.broker.clone();
            }
        }
        if cli.user == "mqtt" && std::env::var("MQTT_USER").is_err() {
            if let Some(mosq) = &cfg.mosquitto {
                cli.user = mosq.user.clone();
            }
        }
        if cli.password.is_none() && cli.password_file.is_none() {
            if let Some(mosq) = &cfg.mosquitto {
                if let Some(pw_file) = &mosq.password_file {
                    cli.password_file = Some(pw_file.into());
                }
            }
        }
        if cli.hue_bridge_ip.is_none() && std::env::var("HUE_BRIDGE_IP").is_err() {
            if let Some(hue) = &cfg.hue {
                cli.hue_bridge_ip = hue.bridge_ip.clone();
            }
        }
        if cli.hue_api_key.is_none() {
            if let Some(hue) = &cfg.hue {
                if let Some(pw_file) = &hue.password_file {
                    if let Ok(key) = fs::read_to_string(pw_file) {
                        cli.hue_api_key = Some(key.trim().to_string());
                    }
                }
            }
        }
        if cli.hue_sync_box_ip.is_none() {
            if let Some(hue) = &cfg.hue {
                cli.hue_sync_box_ip = hue.sync_box_ip.clone();
            }
        }
        if cli.hue_sync_box_token_file.is_none() && cli.hue_sync_box_token.is_none() {
            if let Some(hue) = &cfg.hue {
                if let Some(tf) = &hue.sync_box_token_file {
                    cli.hue_sync_box_token_file = Some(PathBuf::from(tf));
                }
            }
        }
    }


    const DEFAULT_API_URL: &str = "http://127.0.0.1:13335";

    let api_url = if let Some(url) = cli.api_url.clone() {
        url
    } else if let Some(cfg) = &config {
        if let Some(api_cfg) = &cfg.api {
            if let Some(url_file) = &api_cfg.url_file {
                match fs::read_to_string(url_file) {
                    Ok(s) => s.trim().to_string(),
                    Err(e) => {
                        eprintln!("Warning: failed to read API URL file '{}': {}", url_file, e);
                        api_cfg.url.clone().unwrap_or_else(|| DEFAULT_API_URL.to_string())
                    }
                }
            } else if let Some(url) = &api_cfg.url {
                url.clone()
            } else { DEFAULT_API_URL.to_string() }
        } else { DEFAULT_API_URL.to_string() }
    } else { DEFAULT_API_URL.to_string() };


    // Resolve the CLI host address once so local API calls can retain the
    // originating CLI host instead of recording the loopback connection.
    // An IP explicitly forwarded by the API (ZIGDUCK_CLIENT_IP) takes priority.
    if std::env::var_os("ZIGDUCK_CLIENT_IP").is_none() {
        if let Some(ip) = resolve_client_ip(&cli.broker) {
            std::env::set_var("ZIGDUCK_CLIENT_IP", ip);
        }
    }

    let api_password = if let Some(pw) = cli.api_password.clone() {
        pw
    } else if let Some(pf) = &cli.api_password_file {
        fs::read_to_string(pf)?.trim().to_string()
    } else if let Some(cfg) = &config {
        cfg.api.as_ref()
            .and_then(|a| a.password_file.as_ref())
            .and_then(|pf| fs::read_to_string(pf).ok())
            .map(|s| s.trim().to_string())
            .unwrap_or_default()
    } else { String::new() };


    if cli.devices_config.is_none() && std::env::var("DEVICES_CONFIG").is_err() {
        let default_devices = PathBuf::from("/etc/zigduck/devices.json");
        if default_devices.exists() {
            cli.devices_config = Some(default_devices);
        }
    }

    if cli.scenes_config.is_none() && std::env::var("SCENES_CONFIG").is_err() {
        let default_scenes = PathBuf::from("/etc/zigduck/scenesCLI.json");
        if default_scenes.exists() {
            cli.scenes_config = Some(default_scenes);
        }
    }


    let password = if let Some(password_file) = cli.password_file {
        fs::read_to_string(password_file)?.trim().to_string()
    } else if let Some(password) = cli.password {
        password
    } else if let Ok(password) = std::env::var("MQTT_PASSWORD") {
        password
    } else { "".to_string() };


    let hue_api_key = if let Some(key_file) = cli.hue_key_file {
        Some(fs::read_to_string(key_file)?.trim().to_string())
    } else { cli.hue_api_key.or_else(|| std::env::var("HUE_API_KEY").ok()) };

    let sync_box_token = if let Some(tf) = cli.hue_sync_box_token_file {
        Some(fs::read_to_string(tf)?.trim().to_string())
    } else {
        cli.hue_sync_box_token
            .or_else(|| std::env::var("HUE_SYNC_BOX_TOKEN").ok())
    };


    if cli.status {
        fetch_and_print_status_table(
            Some(&api_url),
            &api_password,
            cli.state_file.as_deref(),
            cli.verbose > 0,
        )?;
        return Ok(());
    }

    if cli.state_json {
        let json_str = fetch_state_json(
            Some(api_url.as_str()),
            &api_password,
            cli.state_file.as_deref(),
            false,
        )?;
        let v: serde_json::Value = serde_json::from_str(&json_str)
            .context("Invalid state JSON")?;
        println!("{}", serde_json::to_string_pretty(&v)?);
        return Ok(());
    }

    if let Some(message) = cli.notify.clone() {
        api_notify(&api_url, &api_password, &message, cli.tag.as_deref())?;
        return Ok(());
    }

    if cli.get_notify {
        api_get_notify(&api_url, &api_password)?;
        return Ok(());
    }

    if cli.clear_notify {
        api_clear_notify(&api_url, &api_password)?;
        return Ok(());
    }

    if cli.cards {
        api_get_cards(&api_url, &api_password)?;
        return Ok(());
    }


    let base_topic = if let Some(cfg) = &config {
        cfg.mosquitto.as_ref()
            .map(|m| m.base_topic.clone())
            .unwrap_or_else(|| "zigbee2mqtt".to_string())
    } else { "zigbee2mqtt".to_string() };


    if cli.subscribe {
        let devices = match cli.devices_config.as_ref() {
            Some(_) => ZigduckController::load_devices(cli.devices_config.clone())
                .unwrap_or_default(),
            None => HashMap::new(),
        };

        let mut topics: Vec<String> = Vec::new();

        if let Some(device_query) = cli.device.as_deref() {
            let resolved = devices
                .values()
                .find(|d| {
                    d.friendly_name.eq_ignore_ascii_case(device_query)
                        || d.aliases.iter().any(|a| a.eq_ignore_ascii_case(device_query))
                })
                .map(|d| d.friendly_name.clone())
                .unwrap_or_else(|| device_query.to_string());

            if !devices.values().any(|d| d.friendly_name == resolved) && cli.verbose > 0 {
                println!("{} '{}' not in devices.json — subscribing raw", " ".yellow(), resolved);
            }
            topics.push(format!("{}/{}", base_topic, resolved));
        }

        if let Some(room) = cli.room.as_deref() {
            let mut count = 0;
            for d in devices.values() {
                if d.room.eq_ignore_ascii_case(room) {
                    topics.push(format!("{}/{}", base_topic, d.friendly_name));
                    count += 1;
                }
            }
            if count == 0 { eprintln!("{} No devices in room '{}'", "⚠️".yellow(), room); }
        }

        if let Some(topic) = cli.topic.as_deref() { topics.push(topic.to_string()); }

        if topics.is_empty() {
            topics.push(format!("{}/#", base_topic));
            println!("{} No filter given — subscribing to all of {}/#", "ℹ️".cyan(), base_topic);
        }
        return mqtt_subscribe(&cli.broker, &cli.user, &password, &topics, cli.verbose > 0);
    }


    let mut controller = ZigduckController::new(
        cli.broker, cli.user, password,
        cli.hue_bridge_ip, hue_api_key,
        cli.hue_sync_box_ip, sync_box_token,
        cli.devices_config, cli.scenes_config,
        cli.verbose > 0,
        base_topic.clone(),
    )?;

    // Describe subcommands and direct controls so the trigger is useful even
    // when the command is not a scene.
    if let Some(command) = cli.command.as_ref() {
        controller.trigger_type = "cli_command".to_string();
        controller.trigger_name = format!("{:?}", command);
    }

    // Describe the command that initiated this CLI publishing session. A scene
    // replaces this context with its resolved scene name and shared flow ID.
    if let Some(device) = cli.device.as_deref() {
        controller.trigger_type = "device".to_string();
        controller.trigger_name = device.to_string();
    } else if let Some(room) = cli.room.as_deref() {
        controller.trigger_type = "room".to_string();
        controller.trigger_name = room.to_string();
    } else if cli.publish {
        controller.trigger_type = "manual_publish".to_string();
        controller.trigger_name = cli.topic.clone().unwrap_or_else(|| "mqtt".to_string());
    } else if all_lights_enabled(&cli.all_lights) {
        controller.trigger_type = "all_lights".to_string();
        controller.trigger_name = "all_lights".to_string();
    } else if let Some(direction) = cli.blinds.as_deref() {
        controller.trigger_type = "blinds".to_string();
        controller.trigger_name = direction.to_string();
    }

    if let Some(val) = cli.get_temp.clone() {
        let enabled = match val.to_lowercase().as_str() {
            "false" | "0" | "no" | "off" => false,
            _ => true,
        };
        if enabled {
            let room = cli.room.clone().context("--room is required with --get-temp")?;
            fetch_and_print_room_temps(
                Some(&api_url),
                &api_password,
                cli.state_file.as_deref(),
                &controller,
                &room,
                cli.verbose > 0,
            )?;
            return Ok(());
        }
    }


    if let Some(val) = cli.get_bat.clone() {
        let enabled = match val.to_lowercase().as_str() {
            "false" | "0" | "no" | "off" => false,
            _ => true,
        };
        if enabled {
            let device_name = cli.device.clone().context("--device is required with --get-bat")?;
            fetch_and_print_device_battery(
                Some(&api_url),
                &api_password,
                cli.state_file.as_deref(),
                &controller,
                &device_name,
                cli.verbose > 0,
            )?;
            return Ok(());
        }
    }


    if let Some(cmd) = cli.command {
        match cmd {
            Commands::Timer { action } => match action {
                TimerAction::List => api_list_timers(&api_url, &api_password)?,
                TimerAction::Set { hours, minutes, seconds, topic, payload, name } => {
                    let h = hours.unwrap_or(0);
                    let m = minutes.unwrap_or(0);
                    let s = seconds.unwrap_or(0);
                    if h == 0 && m == 0 && s == 0 {
                        anyhow::bail!("At least one of hours/minutes/seconds must be positive");
                    }
                    let topic = topic.unwrap_or_else(|| format!("{}/timer/finished", base_topic));
                    let payload = payload.unwrap_or_else(|| r#"{"status":"finished"}"#.to_string());
                    api_set_timer(&api_url, &api_password, h, m, s, &topic, &payload, name.as_deref())?;
                }
                TimerAction::Pause { id } => api_pause_timer(&api_url, &api_password, id)?,
                TimerAction::Resume { id } => api_resume_timer(&api_url, &api_password, id)?,
                TimerAction::Cancel { id } => api_cancel_timer(&api_url, &api_password, id)?,
            },
            Commands::Alarm { action } => match action {
                AlarmAction::List => api_list_alarms(&api_url, &api_password)?,
                AlarmAction::Add { hours, minutes, name, days, topic, payload } => {
                    let topic = topic.unwrap_or_else(|| format!("{}/alarm/triggered", base_topic));
                    let payload = payload.unwrap_or_else(|| r#"{"alarm":"triggered"}"#.to_string());
                    api_add_alarm(
                        &api_url,
                        &api_password,
                        hours,
                        minutes,
                        &name,
                        days.as_deref(),
                        &topic,
                        &payload,
                    )?;
                }
                AlarmAction::Remove { time, days } => {
                    api_remove_alarm(&api_url, &api_password, &time, days.as_deref())?;
                }
                AlarmAction::Toggle { time, days } => {
                    api_toggle_alarm(&api_url, &api_password, &time, days.as_deref())?;
                }
            },
            Commands::Snapshot { action } => {
                match action {
                    SnapshotAction::Create { name, scope, room, devices } => {
                        let mut payload = serde_json::json!({
                            "name": name,
                            "scope": scope,
                        });
                        if let Some(r) = room {
                            payload["room"] = r.into();
                        }
                        if let Some(d) = devices {
                            payload["devices"] = d.into();
                        }
                        let topic = format!("{}/control/snapshot/create", base_topic);
                        controller.publish_mqtt(&topic, payload)?;
                    }
                    SnapshotAction::Restore { name } => {
                        let payload = serde_json::json!({ "name": name });
                        let topic = format!("{}/control/snapshot/restore", base_topic);
                        controller.publish_mqtt(&topic, payload)?;
                    }
                }
                return Ok(());
            }
            Commands::Hue { action } => {
                match action {
                    HueAction::Bridge { action } => controller.handle_hue_bridge(action)?,
                    HueAction::Sync   { action } => controller.handle_hue_sync(action)?,
                }
                return Ok(());
            }
        }
        return Ok(());
    }


    if let Some(device_name) = cli.device {
        let state_str = cli.state.as_deref().unwrap_or("on");
        let mut brightness = cli.brightness;
        let mut color = cli.color;
        let state = parse_state(state_str, &mut brightness, &mut color)?;
        controller.control_device_with_params(
            &device_name,
            &state,
            brightness,
            color,
            cli.temperature,
            cli.transition,
        )
    } else if let Some(scene_name) = cli.scene {
        controller.activate_scene(
            &scene_name,
            cli.random,
            cli.room.as_deref()
        )?;
        Ok(())
    } else if let Some(room_name) = cli.room {
        let state_str = cli.state.as_deref().unwrap_or("on");
        let mut brightness = cli.brightness;
        let mut color = cli.color;
        let state = parse_state(state_str, &mut brightness, &mut color)?;
        controller.control_room(
            &room_name,
            &state,
            brightness,
            color,
            cli.temperature,
        )
    } else if let Some(list_arg) = cli.list {
        let what = list_arg.unwrap_or(ListType::Devices);
        controller.list_items(&what, cli.json_output)?;
        Ok(())
    } else if let Some(pair_arg) = cli.pair {
        let duration = pair_arg.unwrap_or(120);
        controller.enter_pairing_mode(duration, cli.watch)
    } else if all_lights_enabled(&cli.all_lights) {
        let state_str = cli.state.as_deref().unwrap_or("on");
        let mut brightness = cli.brightness;
        let mut color = cli.color;
        let state = parse_state(state_str, &mut brightness, &mut color)?;
        controller.control_all_lights(&state, brightness, color)
    } else if let Some(room_name) = cli.cheap_mode {
        controller.cheap_mode(&room_name, cli.delay)
    } else if let Some(direction) = cli.blinds {
        controller.control_blinds(&direction)?;
        return Ok(());
    } else if cli.publish {
        let topic = cli.topic.as_deref().context("--topic required for --publish")?;
        let payload = cli.payload.as_deref().context("--payload required for --publish")?;
        controller.publish_message(topic, payload)?;
        return Ok(());
    } else if cli.json_cmd {
        let device_name = cli.device.context("--device is required for JSON command")?;
        let payload = cli.payload.context("--payload is required for JSON command")?;
        controller.control_device_with_json(&device_name, &payload, &cli.backend)
    } else {
        eprintln!("{} No action specified. Use --help for usage.", "🦆".cyan());
        Ok(())
    }
}


#[cfg(test)]
mod mqtt_metadata_tests {
    use super::*;

    #[test]
    fn adds_metadata_for_cli_trigger_families() {
        let cases = [
            ("manual", "zigduck-cli"),
            ("scene", "Evening"),
            ("device", "Desk lamp"),
            ("room", "Living room"),
            ("cli_command", "AllLights"),
            ("publish", "zigbee2mqtt/test"),
        ];
        for (trigger_type, name) in cases {
            let value = mqtt_payload_with_metadata(
                serde_json::json!({"state":"ON","nested":{"level":2}}),
                Some("192.0.2.20"),
                trigger_type,
                name,
                "run-shared",
            ).unwrap();
            assert_eq!(value["state"], "ON");
            assert_eq!(value["nested"]["level"], 2);
            assert_eq!(value["client_id"], "192.0.2.20");
            assert!(value["time"].as_u64().is_some());
            assert_eq!(value["metadata"]["time"], value["time"]);
            assert_eq!(value["metadata"]["actor"]["type"], "cli");
            assert_eq!(value["metadata"]["emitter"], "cli");
            assert_eq!(value["metadata"]["actor"]["ip"], "192.0.2.20");
            assert_eq!(value["metadata"]["trigger"]["type"], trigger_type);
            assert_eq!(value["metadata"]["trigger"]["name"], name);
            assert_eq!(value["metadata"]["correlation_id"], "run-shared");
            assert!(value["metadata"]["event_id"].as_str().unwrap().starts_with("cli-"));
        }
    }

    #[test]
    fn preserves_scalar_array_null_payloads() {
        for payload in [
            serde_json::json!("hello"),
            serde_json::json!(42),
            serde_json::json!(true),
            serde_json::json!(false),
            serde_json::json!([1, 2]),
            serde_json::Value::Null,
        ] {
            let output = mqtt_payload_with_metadata(
                payload.clone(), None, "manual", "test", "run-1"
            ).unwrap();
            assert_eq!(output, payload);
        }
    }

    #[test]
    fn preserves_existing_client_id_when_ip_is_unavailable() {
        let value = mqtt_payload_with_metadata(
            serde_json::json!({"client_id":"legacy-client","custom":true}),
            None,
            "manual",
            "test",
            "run-2",
        ).unwrap();
        assert_eq!(value["client_id"], "legacy-client");
        assert_eq!(value["custom"], true);
        assert!(value["metadata"]["actor"]["ip"].is_null());
        assert_eq!(value["metadata"]["actor"]["type"], "cli");
        assert!(value["metadata"]["actor"]["id"].is_null());
        assert!(value["metadata"]["actor"]["name"].is_null());
    }

    #[test]
    fn event_ids_are_unique_and_correlation_is_stable() {
        let values: Vec<_> = (0..128)
            .map(|_| mqtt_payload_with_metadata(
                serde_json::json!({}), None, "scene", "Evening", "run-3"
            ).unwrap())
            .collect();
        let ids: std::collections::HashSet<_> = values.iter()
            .map(|value| value["metadata"]["event_id"].as_str().unwrap())
            .collect();
        assert_eq!(ids.len(), values.len());
        assert!(values.iter().all(|value| value["metadata"]["correlation_id"] == "run-3"));
    }
}
