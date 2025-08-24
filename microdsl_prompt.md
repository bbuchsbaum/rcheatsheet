Produce a Micro-DSL v3.1 cheatsheet for the R package {pkg} below.

Rules:
- Pure Markdown only; follow Micro-DSL v3.1 (see grammar for exact structure).
- **Start with @pkg directive** to provide overall package context.
- Include only exported symbols actually present in the package's `NAMESPACE` export list. Mark re-exports with `@x` sigil showing namespace origin.
- **Class definitions:** Document important S3/S4/R6 classes with `@c` to provide context for method dispatch.
- **Prioritize listing exported data objects (`@d`)** that represent important constants, pre-defined configurations, or choices for function parameters.
- **Enhanced type system:** 
    - Use `vec<type>` for vectors (e.g., `vec<chr>` for character vector)
    - Use union types with `|` (e.g., `chr|vec<chr>`, `df|NULL`)
    - Use `...` type for ellipsis parameters with context (e.g., `...:expr` for NSE)
    - Use class types: `s3:classname`, `s4:classname`, `r6:classname`
- **Normalize type representations:** Use built-in abbreviations (`int, dbl, num, chr, lgl, lst, vec, df, tib, tbl, mat, arr, fn, env, obj, NS, any, ..., expr`) or define others in a `Legend:`.
- **Function tags:** Add metadata tags on the line after function signature:
    - `+family:name` for related function groups
    - `+pipe` for pipe-friendly functions
    - `+nse` for non-standard evaluation
    - `+side:type` for side effects (fs, plot, options, network)
    - `+deprecated:replacement` for deprecated functions
- **Entry Line Parameter Lists:** Use inline types `param:type`. If a list exceeds 8 parameters, truncate with `...` after the 8th (e.g., `(p1:t1, ..., p8:t8, ...)`).
- **Generics & Methods:** Define S3/S4 generics with `@g`. Use `!cov [ClassA, ClassB]` to list common dispatch classes. Emit methods (`@m`) **only if** their signature, return type, or behavior differs significantly. Consider `generic.class` notation for clarity.
- Every function/method entry MUST end with either `-> ReturnType` or the `!side` note if it has no return value.
- Group identical signatures with `|` and method/variant classes in `[]`.
- Emit `## Legend:` (global) or `### Legend:` (section-scoped) only if you introduce type codes beyond the built-in set.
- Minimise tokens; keep lines concise. **However, do not omit crucial information needed to effectively use the package's core functionalities.**
- For each numbered section (e.g., `## 2. Section Title`), if there are common usage patterns or important context, add a brief `### Usage:` subsection immediately after the section title.
- **Indented Description Bullets (`Desc` lines):**
    - Primary type information is INLINE in the entry signature (e.g., `@f my_func (path:chr, count:int)`).
    - `Desc` lines for parameters are for:
        - Listing common `(constants: "literal_val", EXPORTED_CONST)` or `(key_funcs: helper_func)`.
        - Providing *brief, essential clarification* if the name/inline type isn't fully self-explanatory.
    - Omit `Desc` for obvious parameters (e.g., `x`) unless they have special behavior.
    - Example: `  - mode : (constants: "read", "write", MODE_FAST) Operation mode.`
- **List families of related constants or simple utility functions** if they share a common naming pattern and purpose.
- At the very end, add a **Meta-Footer** section:
  ```markdown
  ---
  ## Meta-Footer
  - Micro-DSL Version: v3.1
  - Package: {pkg} (Version: [PKG_VERSION_IF_FOUND])
  - Generated: [YYYY-MM-DDTHH:MM:SSZ]
  - Self-check: [brackets_balanced::?] [types_defined::?] [return_or_side_ok::?]
  ```
  (Replace `[PKG_VERSION_IF_FOUND]` or use 'N/A'. Replace `[YYYY-MM-DDTHH:MM:SSZ]` with ISO 8601 timestamp.)

Example (illustrating v3.1 syntax):
```markdown
@pkg demoPkg | Widget processing and configuration toolkit

# demoPkg
## Legend:
- cfg : Configuration object
- wid : Widget class instance

## 1. Setup & Configuration
### Usage:
- Create a `cfg` object with `create_config()`, then use it in `initialize_system()`.
- Use DEFAULT_CFG for quick starts or customize with create_config()

@d DEFAULT_CFG | Default configuration settings -> cfg
@c cfg | Configuration object holding system parameters

@f create_config (retries:int?=3, mode:chr?="normal", paths:vec<chr>?=NULL) | Creates a new configuration -> cfg
  +family:config
  - mode : (constants: "normal", "debug", MODE_VERBOSE) Sets operation mode
  - paths : Optional vector of file paths to monitor

@f initialize_system (config:cfg, ...:any) | Initializes the system with given config !side
  +side:options
  - ... : Additional options passed to subsystems

## 2. Core Operations
@g process_item (item:any, options:lst?) | Processes a generic item -> any
  +family:processing
!cov [BasicItem, AdvancedItem, WidgetItem]

@m process_item.WidgetItem (item:wid, options:lst?, theme:chr?="dark") | Processes a widget item -> wid
  - theme : (constants: "dark", "light", THEME_AUTO) Widget theme

@f> apply_transform (data:df, transform_fn:fn) | Applies a transformation -> df
  +family:transform +pipe
  - transform_fn : (key_funcs: scale_data, normalize_values) Function to apply

@x dplyr::mutate | Add or modify columns in a data frame -> df
  +pipe
```

(Ensure your entire output is valid Markdown and adheres strictly to DSL v3.1)