{ 
  lib,
  ...
} : let
  inherit (lib) types mkOption mkEnableOption;
  automationActionType = import ./automation-action.nix { inherit lib; };
in
types.submodule {
  options = {
    enable = mkEnableOption "this device state change automation";

    description = mkOption {
      type = types.str;
      default = "";
      description = ''
        Human-readable description of this automation.
      '';
      example = "Turn on kitchen lights when the fan starts";
    };

    device = mkOption {
      type = types.str;
      description = ''
        Friendly name or alias of the device to monitor.
      '';
      example = "Kitchen Fan";
    };

    property = mkOption {
      type = types.str;
      description = ''
        Device property to monitor for changes.
        Examples: state, brightness, temperature, occupancy, power.
      '';
      example = "state";
    };

    from = mkOption {
      type = types.nullOr types.anything;
      default = null;
      description = ''
        Optional previous value.
        When specified, the automation only triggers
        when the previous value matches this value.
      '';
      example = "OFF";
    };

    to = mkOption {
      type = types.nullOr types.anything;
      default = null;
      description = ''
        Optional new value.
        When specified, the automation only triggers
        when the new value matches this value.
      '';
      example = "ON";
    };

    actions = mkOption {
      type = types.listOf automationActionType;
      default = [];
      description = ''
        Actions executed when the monitored device property changes
        and the optional from/to conditions match.
      '';
      example = [
        {
          type = "device";
          device = "Kitchen Light";
          operation = "on";
        }
      ];
    };
    
  };}
