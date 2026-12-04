{ 
  lib,
  ...
} : let
  inherit (lib) types mkOption mkEnableOption;
  automationActionType = import ./automation-action.nix { inherit lib; };
in
types.submodule {
  options = {
    enable = mkEnableOption "Enable this dimmer action";
    description = mkOption {
      type = types.str;
      description = ''
        Human-readable description of what this handler does.
      '';
      example = "Turn off the kitchen fan on hold-release";
    };
    extra_actions = mkOption {
      type = types.listOf automationActionType;
      default = [];
      description = ''
        Actions appended after the dimmer's default behaviour.
        Use this to add side effects (e.g. switch a fan on)
        without replacing the built-in dimming logic.
      '';
      example = [
        { type = "mqtt"; topic = "zigduck/Fläkt/set"; message = ''{"state":"ON"}''; }
      ];
    };
    override_actions = mkOption {
      type = types.listOf automationActionType;
      default = [];
      description = ''
        If non-empty, replaces the default dimmer behaviour
        entirely with these actions. Use this to repurpose a
        button (e.g. hold "off" to run a scene instead of merely
        dimming).
      '';
      example = [
        { type = "scene"; scene = "dark"; }
      ];
    };
    
  };}
