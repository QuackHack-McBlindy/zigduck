{
  lib,
  ...
} : let
  inherit (lib) types mkOption mkEnableOption;
  automationActionType = import ./automation-action.nix { inherit lib; };
in
types.submodule {
  options = {
    enable = mkEnableOption "this status card";

    title = mkOption {
      type = types.str;
      description = ''
        Text shown as the card's heading. Unicode and emoji are
        supported (e.g. `𝑿𝑴𝑹`, `𝑩𝑻𝑪`).
      '';
      example = "𝑿𝑴𝑹";
    };

    icon = mkOption {
      type = types.str;
      description = ''
        Font Awesome class rendered in the card header. Any free
        or pro icon class works. See https://fontawesome.com/search
      '';
      example = "fab fa-monero";
    };

    color = mkOption {
      type = types.str;
      default = "#2ecc71";
      description = "Accent colour (hex or CSS colour) used for the card.";
      example = "#a78bfa";
    };

    theme = mkOption {
      type = types.str;
      default = "neon";
      description = ''
        Visual theme applied to the card. One of:
        `neon`, `minimal`, `dark`, `glass`, `colorful`.
      '';
      example = "glass";
    };

    group = mkOption {
      type = types.str;
      default = "default";
      description = ''
        Group name controlling the card's placement on the
        dashboard. Cards sharing the same group are rendered
        together, ordered alphabetically by group name.
      '';
      example = "sensors";
    };

    source = mkOption {
      type = types.enum [ "file" ];
      default = "file";
      description = ''
        Where the card pulls its value from. Currently only
        `file` is supported: a JSON file written by an
        MQTT-triggered automation.
      '';
      example = "file";
    };

    filePath = mkOption {
      type = types.str;
      default = "";
      description = ''
        Absolute path to the JSON file the card reads when
        `source = "file"`. Typically under `/var/lib/zigduck/`.
      '';
      example = "/var/lib/zigduck/xmr.json";
    };

    jsonField = mkOption {
      type = types.str;
      default = "";
      description = ''
        Key in the JSON file whose value is substituted into
        `format` (as `{value}`) to produce the card's main value.
      '';
      example = "current_price";
    };

    detailsJsonField = mkOption {
      type = types.nullOr types.str;
      default = null;
      description = ''
        Optional key in the JSON file whose value is substituted
        into `detailsFormat`. When null, the static `details`
        string is shown instead (legacy behaviour).
      '';
      example = "7d_change";
    };

    format = mkOption {
      type = types.str;
      default = "{value}";
      description = ''
        Format string for the main value. `{value}` is replaced
        with the value of `jsonField`.
      '';
      example = "{value} SEK/kWh";
    };

    detailsFormat = mkOption {
      type = types.str;
      default = "{value}";
      description = ''
        Format string for the details line. `{value}` is replaced
        with the value of `detailsJsonField`.
      '';
      example = "7d: {value}%";
    };

    chart = mkOption {
      type = types.bool;
      default = false;
      description = ''
        Render a sparkline history chart on the card. Requires
        the JSON file to contain a history array (see
        `historyField`).
      '';
    };

    historyField = mkOption {
      type = types.str;
      default = "history";
      description = ''
        Key in the JSON file holding the array of past values
        plotted when `chart = true`.
      '';
      example = "history";
    };

    on_click_action = mkOption {
      type = types.listOf automationActionType;
      default = [];
      description = ''
        Actions to run when the card is clicked. Uses the same
        action DSL as automations.
      '';
      example = [
        { type = "shell"; command = "yo say 'hello from the dashboard'"; }
      ];
    };

    defaultValue = mkOption {
      type = types.str;
      default = "";
      description = ''
        Text shown in place of the main value when the card
        cannot be loaded (missing file, unparsable JSON, absent
        field).
      '';
      example = "-";
    };

    defaultDetails = mkOption {
      type = types.str;
      default = "";
      description = ''
        Text shown in place of the details line when the card
        cannot be loaded.
      '';
      example = "unavailable";
    };

    details = mkOption {
      type = types.str;
      default = "";
      description = ''
        Static details text used when `detailsJsonField` is null.
        Prefer `detailsJsonField` + `detailsFormat` for dynamic
        values; this option is kept for backwards compatibility.
      '';
      example = "Temperature in Hallway";
    };
    
  };}
