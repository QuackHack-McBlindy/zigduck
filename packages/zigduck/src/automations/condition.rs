use chrono::{Local, Timelike};
use ducktrace_logger::*;
use std::time::{SystemTime, UNIX_EPOCH};

use crate::domain::Condition;
use crate::state::ZigduckState;

impl ZigduckState {
    pub async fn check_conditions(&self, conditions: &[Condition]) -> bool {
        for condition in conditions {
            if !self.check_condition(condition).await {
                return false;
            }
        }
        true
    }

    pub async fn check_condition(&self, condition: &Condition) -> bool {
        let raw = self.eval_condition(condition).await;
        if condition.invert { !raw } else { raw }
    }

    async fn eval_condition(&self, condition: &Condition) -> bool {
        match condition.condition_type.as_str() {
            "dark_time" => self.is_dark_time(),
            "someone_home" => self.is_someone_home(),
            "room_occupied" => match &condition.room {
                Some(room) => self.is_motion_triggered(room) || self.has_recent_motion_in_room(room),
                None => false,
            },
            "lights_on" => match &condition.room {
                Some(room) => self.is_any_light_on_in_room(room),
                None => self.is_any_light_on(),
            },
            "time_between" => self.check_time_between(
                condition.start.as_deref(),
                condition.end.as_deref(),
            ),
            "day_of_week" => self.check_day_of_week(&condition.days),
            "state_is" => self.check_state_is(condition).await,
            "compare" => self.check_compare(condition).await,
            other => {
                dt_debug!("Unknown condition type: {}", other);
                false
            }
        }
    }

    pub fn is_dark_time(&self) -> bool {
        if !self.config.dark_time.enabled {
            return true;
        }
        let now = Local::now();
        let hour = now.hour();
        hour >= self.config.dark_time.after || hour <= self.config.dark_time.before
    }

    pub fn is_someone_home(&self) -> bool {
        if let Some(v) = *self.presence_state.read().unwrap() {
            return v;
        }
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();
        let last_motion: u64 = self
            .get_state("apartment", "last_motion")
            .and_then(|s| s.parse().ok())
            .unwrap_or(0);
        const MOTION_GRACE_SECS: u64 = 300;
        last_motion > 0 && now.saturating_sub(last_motion) < MOTION_GRACE_SECS
    }

    fn check_time_between(&self, start: Option<&str>, end: Option<&str>) -> bool {
        let (Some(start_str), Some(end_str)) = (start, end) else {
            dt_debug!("time_between: start/end missing");
            return false;
        };
        let now = Local::now().time();
        let (Ok(start_t), Ok(end_t)) = (
            chrono::NaiveTime::parse_from_str(start_str, "%H:%M"),
            chrono::NaiveTime::parse_from_str(end_str, "%H:%M"),
        ) else {
            dt_debug!("time_between: unparsable {} / {}", start_str, end_str);
            return false;
        };
        if start_t <= end_t {
            now >= start_t && now < end_t
        } else {
            now >= start_t || now < end_t
        }
    }

    fn check_day_of_week(&self, days: &[String]) -> bool {
        if days.is_empty() { return false; }
        let today = Local::now().format("%a").to_string().to_lowercase();
        days.iter().any(|d| d == &today)
    }

    async fn check_state_is(&self, condition: &Condition) -> bool {
        let (Some(device), Some(property)) = (&condition.device, &condition.property) else {
            return false;
        };
        let Some(target) = &condition.value else {
            return false;
        };
        let Some(current) = self.get_device_property(device, property) else {
            return false;
        };
        current == *target
    }

    async fn check_compare(&self, condition: &Condition) -> bool {
        let (Some(device), Some(property)) = (&condition.device, &condition.property) else {
            return false;
        };
        let (Some(op), Some(lower)) = (&condition.operator, &condition.value) else {
            return false;
        };
        let Some(current) = self.get_device_property(device, property) else {
            return false;
        };
        let (Some(n), Some(lo)) = (current.as_f64(), lower.as_f64()) else {
            return false;
        };
        match op.as_str() {
            "lt" => n < lo,
            "lte" => n <= lo,
            "gte" => n >= lo,
            "gt" => n > lo,
            "between" => match condition.value_max.as_ref().and_then(|v| v.as_f64()) {
                Some(hi) => n >= lo && n <= hi,
                None => false,
            },
            _ => false,
        }
    }

    pub async fn check_time_range(
        &self,
        start: &Option<String>,
        end: &Option<String>,
        days: &[String],
    ) -> bool {
        let now = Local::now();
        let current_day = now.format("%a").to_string().to_lowercase();

        if !days.iter().any(|day| day == &current_day) {
            return false;
        }

        if end.is_none() {
            if let Some(start_str) = start {
                if let Ok(start_time) = chrono::NaiveTime::parse_from_str(start_str, "%H:%M") {
                    let current_time = now.time();
                    return current_time.hour() == start_time.hour()
                        && current_time.minute() == start_time.minute();
                }
            }
            return false;
        }

        if let (Some(start_str), Some(end_str)) = (start, end) {
            if let (Ok(start_time), Ok(end_time)) = (
                chrono::NaiveTime::parse_from_str(start_str, "%H:%M"),
                chrono::NaiveTime::parse_from_str(end_str, "%H:%M"),
            ) {
                let current_time = now.time();
                return current_time >= start_time && current_time <= end_time;
            }
        }

        if let Some(start_str) = start {
            if let Ok(start_time) = chrono::NaiveTime::parse_from_str(start_str, "%H:%M") {
                if now.time() < start_time {
                    return false;
                }
            }
        }
        if let Some(end_str) = end {
            if let Ok(end_time) = chrono::NaiveTime::parse_from_str(end_str, "%H:%M") {
                if now.time() > end_time {
                    return false;
                }
            }
        }
        true
    }

    pub async fn check_time_based_automations(&self) {
        for (name, automation) in &self.automations.time_based {
            if !automation.enable {
                continue;
            }
            let schedule_matches = self
                .check_time_range(
                    &automation.schedule.start,
                    &automation.schedule.end,
                    &automation.schedule.days,
                )
                .await;

            if schedule_matches && self.check_conditions(&automation.conditions).await {
                for action in &automation.actions {
                    if let Err(e) = self
                        .execute_automation_action(action, "time_based", "global")
                        .await
                    {
                        dt_debug!("Error executing time-based automation: {}", e);
                    }
                }
            }
            let _ = name;
        }
    }

    pub async fn check_presence_automations(&self) {
        for (name, automation) in &self.automations.presence_based {
            if !automation.enable {
                continue;
            }
            let all_no_motion = automation.motion_sensors.iter().all(|sensor| {
                match self.motion_tracker.read() {
                    Ok(tracker) => tracker
                        .last_motion
                        .get(sensor)
                        .and_then(|last| SystemTime::now().duration_since(*last).ok())
                        .map(|d| d.as_secs() >= automation.no_motion_duration)
                        .unwrap_or(false),
                    Err(_) => false,
                }
            });

            if all_no_motion && self.check_conditions(&automation.conditions).await {
                for action in &automation.actions {
                    if let Err(e) = self
                        .execute_automation_action(action, "presence_based", "global")
                        .await
                    {
                        dt_debug!("Error executing presence automation: {}", e);
                    }
                }
            }
            let _ = name;
        }
    }
}
