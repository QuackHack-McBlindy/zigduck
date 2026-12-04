{ 
  lib,
  ...
} : let
  inherit (lib) types mkOption;
in
types.submodule {
  options = {
    icon = mkOption {
      type = types.str;
      default = "mdi:toilet";
      description = ''
        Material Design Icons (MDI) identifier rendered by the
        dashboard for this room. Must include the `mdi:` prefix.
        Catalogue: https://pictogrammers.com/library/mdi/
      '';
      example = "mdi:food-fork-drink";
    };
    aliases = mkOption {
      type        = types.nullOr (types.listOf types.str);
      default     = null;
      description = "Alternative names for this room.";
      example     = [ "sovrum" "sovrummet" "bedroom" ];
    };
    entertainment = mkOption {
      type = types.bool;
      default = false;
      description = ''
        Marks this room as a Philips Hue Play HDMI Sync Box
        entertainment area. Rooms with this flag enabled are
        eligible for Hue-synced lighting (see
        `house.zigbee.hueSyncBox`).
      '';
      example = true;
    };

  };}
