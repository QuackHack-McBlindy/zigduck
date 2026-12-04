{ 
  lib,
  ...
} : let
  inherit (lib) types mkOption;
in
types.oneOf [
  types.str

  (types.submodule {
    options = {
      type = mkOption {
        type = types.enum [
          "mqtt"
          "shell"
          "device"
          "scene"
          "wait"
          "snapshot"
          "restore"
        ];
        default = "shell";
        description = ''
          Discriminator selecting how this action is executed.

          Each value consumes a different subset of the other options:

            shell    > command
            mqtt     > topic, message
            device   > device, operation, property, value
            scene    > scene
            wait     > duration
            snapshot > snapshot_name, scope, room, devices
            restore  > snapshot_name

          A plain string may be supplied as shorthand for:
          { type = "shell"; command = <string>; }
        '';
        example = "device";
      };

      device = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          Friendly name or alias of the target device.
          Used when type = "device".
        '';
        example = "Kitchen Light";
      };

      operation = mkOption {
        type = types.nullOr (types.enum [
          "set" "toggle" "on" "off" "open" "close" "read"
        ]);
        default = null;
        description = ''
          Operation to perform on the device.

            set    > Set a property to a specified value.
            toggle > Toggle the device state.
            on     > Turn the device on.
            off    > Turn the device off.
            open   > Open the device.
            close  > Close the device.
            read   > Read the current device state.
        '';
        example = "set";
      };

      property = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          Device property to operate on or read.
          Examples: state, brightness, temperature, position.
        '';
        example = "brightness";
      };

      value = mkOption {
        type = types.nullOr types.anything;
        default = null;
        description = ''
          Value to assign when operation = "set".
          Supports strings, numbers, booleans and structured values.
        '';
        example = 80;
      };

      command = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          Shell command executed when type = "shell".
          Runs under the zigduck daemon's environment, so
          zigduck-cli, jq, curl, yo, etc. are available.
        '';
        example = "zigduck-cli --notify 'Door opened'";
      };

      topic = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          MQTT topic to publish to when type = "mqtt".
          Must be fully qualified with the configured baseTopic.
        '';
        example = "zigduck/effects/flash";
      };

      message = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          MQTT payload to publish when type = "mqtt".
          Prefer JSON-encoded device commands.
        '';
        example = ''{"state":"ON"}'';
      };

      scene = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          Name of a scene defined under house.zigbee.scenes.
        '';
        example = "kitchenFadeOff";
      };

      duration = mkOption {
        type = types.nullOr types.int;
        default = null;
        description = ''
          Seconds to wait before continuing when type = "wait".
        '';
        example = 5;
      };

      snapshot_name = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          Identifier used to store and later recall a snapshot.
          Required for snapshot and restore actions.
        '';
        example = "before_timer";
      };

      scope = mkOption {
        type = types.nullOr (types.enum [ "global" "room" "devices" ]);
        default = null;
        description = ''
          What to capture when type = "snapshot":

            global  > Every device known to the daemon.
            room    > Devices in a single room.
            devices > An explicit list of devices.

          Defaults to global when omitted.
        '';
        example = "room";
      };

      room = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = ''
          Room whose devices should be captured when scope = "room".
          Matches house.zigbee.devices.*.room.
        '';
        example = "bedroom";
      };

      devices = mkOption {
        type = types.nullOr (types.listOf types.str);
        default = null;
        description = ''
          Friendly names of devices to capture when scope = "devices".
          Must match friendly_name entries under house.zigbee.devices.
        '';
        example = [ "PC" "Taket Sovrum 1" ];
      };
    };
    
  })]
