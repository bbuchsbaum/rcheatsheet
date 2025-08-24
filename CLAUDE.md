# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

**rcheatsheet** is a Python tool that generates Micro-DSL v3.1 cheatsheets for R packages using LLMs. It analyzes R package source code and produces concise, structured documentation in a domain-specific language format optimized for LLM consumption.

## Common Development Commands

### Installation

#### Option 1: Bare Installation (Recommended for simple usage)
```bash
# Install standalone executable to ~/bin/
./install_bare.sh

# Usage after installation:
rcheatsheet /path/to/R/package
```

#### Option 2: Full Installation (with configuration files)
```bash
# Install the tool to ~/bin/ and configuration to ~/.config/rcheatsheet/
./install_rcheatsheet.sh

# After installation, the tool is available as:
rcheatsheet <package_path> [options]
```

### Dependencies
```bash
# Install Python dependencies (required)
pip install litellm
pip install python-dotenv  # optional, for .env file support
```

### Running the Tool
```bash
# Generate cheatsheet for an R package (uses Gemini 2.5 Pro by default)
python rcheatsheet.py /path/to/R/package

# With specific model
python rcheatsheet.py /path/to/R/package --model gpt4
python rcheatsheet.py /path/to/R/package --model claude3-opus

# With custom output file
python rcheatsheet.py /path/to/R/package --outfile custom_cheatsheet.md

# Other options
python rcheatsheet.py /path/to/R/package --temperature 0.2 --max-tokens 4096
```

### Available Models
- `gemini2.5` or `gemini-2.5-pro` - Google Gemini 2.5 Pro (default, extended context)
- `gpt4`, `gpt4-turbo`, `gpt3.5` - OpenAI models
- `claude3-opus`, `claude3-sonnet`, `claude3-haiku` - Anthropic models
- `gemini-pro` - Standard Gemini Pro

### Testing
```bash
# Test with the included example cheatsheet
python rcheatsheet.py . --model gpt4 --outfile test_output.md

# Verify the output follows Micro-DSL v3.0 format
# Check that brackets are balanced and DSL syntax is correct
```

## Code Architecture

### Core Components

1. **rcheatsheet.py** - Main script with the following key functions:
   - `gather_package_code()`: Collects R package source files (DESCRIPTION, NAMESPACE, R/*.R)
   - `build_prompt()`: Combines the Micro-DSL prompt template with package code
   - `call_llm()`: Interfaces with LiteLLM to generate cheatsheets
   - Configuration loading from `~/.config/rcheatsheet/`

2. **Configuration Files** (stored in `~/.config/rcheatsheet/`):
   - `microdsl_prompt.md`: Template prompt with `{pkg}` placeholder for package name
   - `microdsl.grammar`: Micro-DSL v3.0 grammar specification
   - `.env` (optional): API keys and environment variables

3. **install_rcheatsheet.sh**: Installation script that:
   - Copies `rcheatsheet.py` to `~/bin/rcheatsheet` (executable)
   - Creates `~/.config/rcheatsheet/` directory
   - Copies configuration files to the config directory

### Key Design Patterns

- **LLM Integration**: Uses LiteLLM for model-agnostic LLM access
- **Configuration Management**: Separates prompts/grammar from code for easy updates
- **Model Aliases**: Supports shortcuts like "gpt4", "claude3-opus" mapped to full model names
- **R Package Analysis**: Automatically extracts exported functions from NAMESPACE and source from R/ directory

### Micro-DSL v3.1 Format

The tool generates cheatsheets following a strict DSL with enhanced features:

**Core Elements:**
- Package context: `@pkg package_name | description`
- Function signatures: `@f function_name (param:type) | Description -> ReturnType`
- Generics/Methods: `@g`, `@m` with `!cov` for dispatch classes
- Class definitions: `@c` for S3/S4/R6 classes
- Re-exports: `@x namespace::function` 
- Data objects: `@d` for exported constants

**Enhanced Type System:**
- Vector types: `vec<chr>`, `vec<int>`
- Union types: `df|NULL`, `chr|vec<chr>`
- Ellipsis with context: `...:expr` for NSE
- Class types: `s3:myclass`, `s4:myclass`

**Function Metadata Tags:**
- `+family:name` - Group related functions
- `+pipe` - Pipe-friendly functions
- `+nse` - Non-standard evaluation
- `+side:fs` - Side effects (fs/plot/options/network)

See `MIGRATION_v3.0_to_v3.1.md` for details on the improvements from v3.0.

## Important Notes

- The tool limits R file inclusion to 20 files to avoid overly long prompts
- Grammar is prepended to output for context
- Requires API keys for the chosen LLM (via environment variables or .env file)
- Output follows strict Micro-DSL v3.0 format - no prose or commentary allowed