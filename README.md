# rcheatsheet

Generate concise Micro-DSL cheatsheets for R packages using LLMs.

## Quick Setup

### 1. Clone and Install

```bash
# Clone the repository
git clone https://github.com/yourusername/rcheatsheet.git
cd rcheatsheet

# Install Python dependencies
pip install litellm python-dotenv

# Make executable and install to ~/bin/
./install_bare.sh
```

### 2. Configure API Keys

Set your LLM API key (at least one required):

```bash
# Option A: Environment variable
export GEMINI_API_KEY="your-api-key"    # For Google Gemini (default)
# OR
export OPENAI_API_KEY="your-api-key"    # For GPT models  
# OR
export ANTHROPIC_API_KEY="your-api-key" # For Claude models

# Option B: Create .env file
echo "GEMINI_API_KEY=your-api-key" > ~/.env
```

### 3. Generate Cheatsheets

```bash
# Basic usage (uses Gemini 2.5 Pro by default)
rcheatsheet /path/to/R/package

# With specific model
rcheatsheet /path/to/R/package --model gpt4
rcheatsheet /path/to/R/package --model claude3-opus

# Save to specific file
rcheatsheet /path/to/R/package --outfile my_cheatsheet.md
```

## Available Models

- **Google**: `gemini2.5` (default), `gemini-pro`
- **OpenAI**: `gpt4`, `gpt4-turbo`, `gpt3.5`
- **Anthropic**: `claude3-opus`, `claude3-sonnet`, `claude3-haiku`

## What It Does

rcheatsheet analyzes R package source code (DESCRIPTION, NAMESPACE, R/*.R files) and generates structured documentation in Micro-DSL format - a concise domain-specific language optimized for LLM consumption.

## Files

- `rcheatsheet.py` - Main script
- `microdsl_prompt.md` - Prompt template for LLMs
- `microdsl.grammar` - Micro-DSL grammar specification
- `install_bare.sh` - Simple installation script
- `CLAUDE.md` - Development notes

## License

MIT