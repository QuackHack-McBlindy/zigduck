{ 
  lib,
  ...
} : s: lib.filterAttrs (_: v: v != null) s
