{ 
  lib,
  ...
} : let
  inherit (lib) types mkOption;

  conditionType = types.addCheck (types.submodule {
    options = {
      type = mkOption {
        type = types.enum [
          "dark_time"
          "someone_home"
          "room_occupied"
          "lights_on"
          "time_between"
          "day_of_week"
          "state_is"
          "compare"
        ];
        description = ''
          Kind of condition to evaluate.

            dark_time     -> currently inside the configured dark window
            someone_home  -> any presence tracker reports home
            room_occupied -> `room` currently reports occupancy
            lights_on     -> any light in `room` is on
            time_between  -> current HH:MM is within [start, end)
            day_of_week   -> today is in `days`
            state_is      -> device.property == value
            compare       -> device.property <op> value
        '';
        example = "dark_time";
      };

      invert = mkOption {
        type = types.bool;
        default = false;
        description = ''
          Invert the result of this condition after evaluation.
          This is the canonical way to express "not <condition>",
          including negations of the boolean leaves (e.g. `dark_time`
          with `invert = true` means "not dark"). Use `invert` rather
          than the retired `value = false` idiom from earlier releases.
        '';
        example = true;
      };

      room = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Room for `room_occupied` / `lights_on`.";
        example = "kitchen";
      };

      device = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Target device for `state_is` / `compare`.";
        example = "Bedroom Sensor";
      };

      property = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Device property for `state_is` / `compare`.";
        example = "temperature";
      };

      value = mkOption {
        type = types.nullOr types.anything;
        default = null;
        description = ''
          Target value for `state_is`, and lower bound for
          `compare`. Must be present for both; a `null` value is
          accepted only when the underlying device property is
          genuinely nullable.
        '';
        example = "ON";
      };

      operator = mkOption {
        type = types.nullOr (types.enum [ "lt" "lte" "gte" "gt" "between" ]);
        default = null;
        description = ''
          Ordering operator for `compare`. Equality / inequality are
          covered by `state_is` + `invert`, so `eq` / `neq` are not
          accepted here.
        '';
        example = "lte";
      };

      value_max = mkOption {
        type = types.nullOr types.anything;
        default = null;
        description = "Upper bound for `compare` when `operator = \"between\"`.";
        example = 25;
      };

      start = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Start of the window for `time_between`, as `HH:MM` (24-hour).";
        example = "22:00";
      };

      end = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "End of the window for `time_between`, as `HH:MM` (24-hour).";
        example = "06:00";
      };

      days = mkOption {
        type = types.listOf (types.enum [ "mon" "tue" "wed" "thu" "fri" "sat" "sun" ]);
        default = [];
        description = "Days for `day_of_week`. Ignored by every other type.";
        example = [ "mon" "tue" "wed" "thu" "fri" ];
      };

      conditions = mkOption {
        type = types.listOf conditionType;
        default = [];
        description = ''
          Nested conditions, reserved for future combinators
          (`all_of` / `any_of` / `not`). The enum currently has no
          combinator types, so this list must stay empty; it is
          defined recursively so that adding one later needs no
          schema change.
        '';
      };
    };
  }) (c:
    let
      t = c.type or null;
      has = k: c ? ${k} && c.${k} != null;
      hhmm = s: builtins.match "[0-2][0-9]:[0-5][0-9]" s != null;
      boolTypes = [ "dark_time" "someone_home" "room_occupied" "lights_on" ];
    in
    if builtins.elem t boolTypes then
      (if (c ? value) && c.value != null
       then "condition '${t}': 'value' is not supported; use 'invert = true' to negate"
       else if (t == "room_occupied" || t == "lights_on") && !(has "room")
       then "condition '${t}': 'room' is required"
       else true)

    else if t == "time_between" then
      (if !(has "start") || !(has "end")
       then "condition 'time_between': both 'start' and 'end' are required (HH:MM)"
       else if !(hhmm c.start)
       then "condition 'time_between': 'start' must be HH:MM, got '${c.start}'"
       else if !(hhmm c.end)
       then "condition 'time_between': 'end' must be HH:MM, got '${c.end}'"
       else true)

    else if t == "day_of_week" then
      (if (c.days or []) == []
       then "condition 'day_of_week': 'days' must be non-empty"
       else true)

    else if t == "state_is" then
      (if !(has "device")
       then "condition 'state_is': 'device' is required"
       else if !(has "property")
       then "condition 'state_is': 'property' is required"
       else if !(c ? value)
       then "condition 'state_is': 'value' is required (may be null only for nullable properties)"
       else true)

    else if t == "compare" then
      (if !(has "device")
       then "condition 'compare': 'device' is required"
       else if !(has "property")
       then "condition 'compare': 'property' is required"
       else if !(c ? value)
       then "condition 'compare': 'value' is required"
       else if !(has "operator")
       then "condition 'compare': 'operator' is required"
       else if c.operator == "between" && !(has "value_max")
       then "condition 'compare': 'value_max' is required when operator = \"between\""
       else if c.operator != "between" && has "value_max"
       then "condition 'compare': 'value_max' is only valid when operator = \"between\""
       else true)

    else true
  );
in
conditionType
