Produce a Micro-DSL v3.4 **source** format cheatsheet for the R package {pkg} from the code context provided.

**Output contract**
- Pure Markdown following Micro-DSL v3.4 **source** grammar (no prose, no headings outside the grammar).
- **Start with `@pkg`** and then the sections as needed (Type Aliases, Constraint Definitions, sections of entries, Dependencies, Meta-Footer).
- **Only exported symbols** (functions, generics, methods, classes, data, re-exports). Use authoritative sources in this order:
  1) `NAMESPACE` (`export()`, `S3method()`, `exportClasses()`, `exportMethods()`, `exportPattern()`)
  2) roxygen `@export` tags
  3) If both absent, skip the symbol (do not guess).

**Cheatsheet size**
- **Target ≤ 250 lines or ≤ 2,500 tokens**. If over budget:
  - Prioritize: (1) user-facing functions in core families, (2) S3/S4 classes, (3) generics with coverage, (4) re-exports.
  - Truncate less-used helpers; keep families coherent.
  - Record coverage in Meta-Footer.

**Sigils (v3.4)**
- Use specific object system sigils: `@f`, `@d`, `@x`, `@s3g`, `@s3m`, `@s3c`, `@s4g`, `@s4m`, `@s4c`, `@s7g`, `@s7m`, `@s7c`, `@r6c`.

**Type system (v3.4 + aliases)**
- Scalars: `int, dbl, chr, lgl, raw, cpl`. Vectors: `vec<T>` or `T[]`. Matrices: `mat<T>`. Arrays: `arr<T,dims>`. Lists: `lst<T>` or `lst{field:T,...}`. Frames: `df, tbl, data.table`. Factors: `fct, ord`. Dates: `Date, POSIXct, POSIXlt`. Class types: `s3:Class`, `s4:Class`, `r6:Class`, `s7:Class`. Nullable: `T?`. Unions: `T1|T2`. Any: `any`. Ellipsis: `...` or `...:expr`.
- **Add these aliases at top** (adjust if package differs):

```
Type Aliases:
DF = df|tbl|data.table
V<T> = vec<T>
Fml = s3:formula
Gg = s3:ggplot
```

- Prefer `s3:formula` via `Fml`. Prefer explicit vectors vs scalars.

**Constrained types (v3.4)**
- Enums: `chr["opt1"|"opt2"]` from `match.arg()` or `switch()` cases with literals.
- Ranges: `int[min..max]`, `dbl[min..max]` from `stopifnot`/checks/comparisons (`0<=x&&x<=1`).
- Patterns: `chr[/regex/]` from validators.
- Exclusions: `&!=[...]` if code forbids explicit values.
- References: `@ref:constraint_name`.

**Inference heuristics (apply silently; do not print the reasoning)**
- Types from defaults: logical → `lgl`; integers → `int`; decimal → `dbl`; string → `chr`; `NULL` → make param nullable (`T?`); `c(...)` → `vec<T>`.
- Common names: `data|.data|tbl|df` → `DF`; `formula|f` → `Fml`; `weights` → `vec<dbl>`; `na.rm` → `lgl`.
- Returns: predict-like → `vec<dbl>|lst`; print/plot methods → `invisible:any` or `Gg`.
- S3 generics: detect `UseMethod("name")` → `@s3g`. S3 methods: `generic.class` → `@s3m`.
- S4: `setGeneric`, `setMethod`, `setClass` map to `@s4g`, `@s4m`, `@s4c` with `slots` and `extends`.
- R6: `R6Class("Name")` → `@r6c` with `fields`, `methods`, `inherits`.

**Metadata tags (add when observed or confidently inferred)**
- `+family:group` (group related APIs)
- `+pipe:in|out` (first arg is data-like and returned in same "shape" → `in|out`; otherwise `in` if pipe-friendly input only)
- `+nse:params` for NSE parameters
- `+side:effect[details]` with sub-facets (`fs[read|write|delete]`, `plot[device|file]`, `console[print|message]`, `network[http|socket]`, `options[get|set]`, `db[read|write]`)
- `+perf:O(...)` when complexity is clear (e.g., `O(n)`, `O(n log n)`, `O(n^2)`)
- `+mem:usage` (`minimal`, `~input`, `2x_input`, `high`)
- `+compute:intensity` (`light`, `moderate`, `heavy`)
- `+wraps:function` when a thin wrapper is obvious
- `+calls:func1,func2` for key internals
- `+see:related1,related2` for user navigation
- `+parallel:capable` when using `parallel|future|foreach|BiocParallel`
- `+deterministic:false` when RNG or parallel non-reproducibility is present
- `+pure:false` if side-effects exist

**Semantic annotations (v3.4)**
- Put under each parameter line as needed:
`@controls:aspect @affects:target @requires:cond @validates:constraint @units:... @lifecycle:stage @purpose:role @when:cond @implies:consequence @example:value @default-reason:why @immutable @cached @lazy`
- Prefer concise, meaningful annotations over exhaustive lists.

**Classes (v3.4)**
- `@s4c` and `@r6c` must list slots/fields (with types and constraints), methods (names and signatures), extends/inherits, and any validity rules.

**Generics coverage**
- For each `@s3g`/`@s4g`, add `!cov [Class1, Class2, ...]` with **short** class list from actual methods.

**Re-exports**
- Use `@x` for re-exports from other packages; add `+wraps:pkg::sym` and `+see:` to original.

**Formatting**
- Indent with **2 spaces**. One blank line between entries. No tabs. Keep lines ≤ 100 chars where possible.
- Optional short verbatim R code blocks allowed inside entries only (≤ 6 lines) if clarifying.

**Do not**
- Do not include non-exported symbols, TODOs, or speculative content.
- Do not show your analysis or steps. Output only the final Micro-DSL source.

---

### Output skeleton (adapt to the package)

```
@pkg {pkg} | {one-line description from DESCRIPTION:Title}

## Type Aliases:
DF = df|tbl|data.table
V<T> = vec<T>
Fml = s3:formula
Gg = s3:ggplot

## Constraint Definitions:
@constraint positive_weights | Positive numeric weights
  type: vec<dbl>
  validates: all(. > 0)

# {Package Name}

## 1. Core

@f foo (data:DF, formula:Fml, method:chr["a"|"b"]?="a", alpha:dbl[0..1]?=0.05, ...:expr) | Short description -> df
  +family:model +pipe:in|out +compute:moderate
  - data : @requires:complete-cases @purpose:dataset
  - formula : @purpose:model-spec
  - method : @controls:algorithm
  - alpha : @purpose:threshold @units:probability

@s3g predict (object:s3:lm|s3:glm, newdata:DF?, type:chr["response"|"link"]?="response", ...:any) | Generate predictions -> V<dbl>
  +family:model +pipe:in +deterministic:true
  !cov [lm, glm]

@x %>% | Pipe from magrittr -> any
  +wraps:magrittr::`%>%` +see:dplyr::mutate

## Dependencies
- Imports: pkgA, pkgB
- Suggests: pkgC

---
## Meta-Footer
- Micro-DSL Version: v3.4-source
- Package: {pkg} (Version: X.Y.Z)
- Generated: [ISO-8601]
- Features: types[constrained] sigils[specific] metadata[rich] semantics[annotated]
- Coverage: {n_documented_exports} / {n_total_exports} exports
- Provenance: exports[NAMESPACE], enums[match.arg/switch], constraints[assertions/checks]
```