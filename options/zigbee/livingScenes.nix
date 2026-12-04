{
  config,
  lib,
  pkgs,
  ...
} : let
  inherit (lib) mkOption types;
in {
  
  options.house.zigbee.livingScenes = mkOption {
    type = types.attrsOf (types.submodule {
      freeformType = types.attrsOf types.attrs;
  
      options = {
        _aliases = mkOption {
          type = types.listOf types.str;
          default = [];
          description = "Alternative names / aliases for this living scene";
        };
  
        colors = mkOption {
          type = types.listOf types.str;
          description = "Colors defining the gradient";
        };
  
        interval = mkOption {
          type = types.int;
          default = 300;
          description = "Gradient transition interval in seconds";
        };
      };
    });
  
    default = {};
    description = "Dynamic color-gradient scenes for Zigbee devices";

  };}


