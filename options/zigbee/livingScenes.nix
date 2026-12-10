{
  config,
  lib,
  pkgs,
  ...
}: {
  options.house.zigbee.livingScenes = lib.mkOption {
    type = lib.types.attrsOf (lib.types.submodule {
      freeformType = lib.types.attrsOf lib.types.attrs;

      options = {
        _aliases = lib.mkOption {
          type = lib.types.listOf lib.types.str;
          default = [];
          description = "Alternative names / aliases for this living scene";
        };

        colors = lib.mkOption {
          type = lib.types.listOf lib.types.str;
          description = "Colors defining the gradient";
        };

        interval = lib.mkOption {
          type = lib.types.int;
          default = 300;
          description = "Gradient transition interval in seconds";
        };
      };
    });

    default = {};
    description = "Dynamic color-gradient scenes for Zigbee devices";
  };
}
