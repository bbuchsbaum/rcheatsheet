#!/bin/bash
# install_bare.sh - Install rcheatsheet as a standalone command in ~/bin

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "Installing rcheatsheet to ~/bin..."

# Create ~/bin if it doesn't exist
mkdir -p ~/bin

# Copy the script
cp rcheatsheet_bin ~/bin/rcheatsheet

# Make it executable
chmod +x ~/bin/rcheatsheet

# Check if ~/bin is in PATH
if [[ ":$PATH:" != *":$HOME/bin:"* ]]; then
    echo -e "${YELLOW}Warning: ~/bin is not in your PATH${NC}"
    echo "Add this line to your ~/.bashrc or ~/.zshrc:"
    echo -e "${GREEN}export PATH=\"\$HOME/bin:\$PATH\"${NC}"
    echo ""
fi

# Check if litellm is installed
if ! python3 -c "import litellm" 2>/dev/null; then
    echo -e "${YELLOW}Warning: litellm is not installed${NC}"
    echo "Install it with:"
    echo -e "${GREEN}pip install litellm${NC}"
    echo ""
fi

# Check for API keys
echo "Make sure you have set the appropriate API key environment variable:"
echo "  - For Gemini (default): GEMINI_API_KEY"
echo "  - For OpenAI: OPENAI_API_KEY"
echo "  - For Anthropic: ANTHROPIC_API_KEY"
echo ""

echo -e "${GREEN}✓ Installation complete!${NC}"
echo ""
echo "Usage:"
echo "  rcheatsheet /path/to/R/package"
echo "  rcheatsheet /path/to/R/package -o output.md"
echo ""
echo "Example:"
echo "  rcheatsheet ~/code/dplyr"