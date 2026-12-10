{ 
  lib,
  ...
} : let
  inherit (lib) types mkOption;
in
types.submodule {
  options = {
    row_xpath = mkOption {
      type = types.nullOr types.str;
      default = null;
      description = ''
        XPath selecting each programme row.
        Scraper default: `//table[@id="channel-schedule"]//tr`.
      '';
      example = "//div[contains(@class,'programme-row')]";
    };

    time_xpath = mkOption {
      type = types.nullOr types.str;
      default = null;
      description = ''
        XPath relative to a row, locating the element containing
        the start time.
        Scraper default: `.//time`.
      '';
      example = ".//span[@class='airtime']";
    };

    time_attr = mkOption {
      type = types.nullOr types.str;
      default = null;
      description = ''
        Attribute of the time element to read. Set to `""` to
        always use the element's text content.
        Scraper default: `"datetime"`.
      '';
      example = "data-start";
    };

    title_xpath = mkOption {
      type = types.nullOr types.str;
      default = null;
      description = ''
        XPath relative to a row, locating the title element.
        Scraper default: `.//a[contains(@class, "program-title")]`.
      '';
      example = ".//h3";
    };

    desc_xpath = mkOption {
      type = types.nullOr types.str;
      default = null;
      description = ''
        XPath relative to a row, locating the description element.
        Set to `""` to disable descriptions.
        Scraper default: `.//p`.
      '';
      example = ".//div[@class='synopsis']";
    };

    time_formats = mkOption {
      type = types.nullOr (types.listOf types.str);
      default = null;
      description = ''
        strptime formats tried in order, after ISO 8601 is
        attempted.
        Scraper default: `[ "%H:%M" "%H.%M" ]`.
      '';
      example = [ "%I:%M %p" "%I:%M%p" "%H:%M" ];
    };

    time_strip_pattern = mkOption {
      type = types.nullOr types.str;
      default = null;
      description = ''
        Regex applied to the raw time string before strptime.
        Set to `""` to disable stripping - required when the
        format keeps a literal AM/PM marker.
        Scraper default: `"[^\\d:\\.]"`.
      '';
      example = "[^\\d:\\.APM ]";
    };

    default_duration_minutes = mkOption {
      type = types.nullOr types.ints.positive;
      default = null;
      description = ''
        Fallback duration when the next entry's start time can't
        be parsed.
        Scraper default: `30`.
      '';
      example = 45;
    };

    timezone_offset_hours = mkOption {
      type = types.nullOr types.number;
      default = null;
      description = ''
        Fixed offset applied to every parsed time, in hours. May
        be fractional (e.g. `5.5`). `null` = use the scraper's
        built-in global `TIME_OFFSET`.
      '';
      example = 2;
    };

    pm_heuristic_after_hour = mkOption {
      type = types.nullOr (types.ints.between 0 23);
      default = null;
      description = ''
        Only relevant for 12-hour formats that lack an explicit
        AM/PM marker. Once the previous programme reached or
        passed this hour, later ambiguous AM hours are promoted
        to PM. `null` disables the heuristic.
      '';
      example = 12;
    };
    
  };}

