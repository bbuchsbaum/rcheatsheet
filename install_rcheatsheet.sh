#!/bin/bash
# install_rcheatsheet.sh - Installs rcheatsheet.py and its configuration files.

set -e # Exit immediately if a command exits with a non-zero status.

# Define source files in the current directory
SOURCE_SCRIPT="rcheatsheet.py"
SOURCE_PROMPT="microdsl_prompt.md"
SOURCE_GRAMMAR="microdsl.grammar"
SOURCE_PROMPT_V34="microdsl_v3.4_source_prompt.md"
SOURCE_GRAMMAR_V34="microdsl_v3.4_source.grammar"
SOURCE_ENV=".env"

# Define target directories and final script name
TARGET_BIN_DIR="${HOME}/bin"
TARGET_SCRIPT_NAME="rcheatsheet"
CONFIG_PARENT_DIR="${HOME}/.config"
CONFIG_DIR_NAME="rcheatsheet" # This is the APP_NAME from the python script
TARGET_CONFIG_DIR="${CONFIG_PARENT_DIR}/${CONFIG_DIR_NAME}"

# Check if source files exist
if [ ! -f "${SOURCE_SCRIPT}" ]; then
    echo "Error: ${SOURCE_SCRIPT} not found in the current directory."
    exit 1
fi
if [ ! -f "${SOURCE_PROMPT}" ]; then
    echo "Error: ${SOURCE_PROMPT} not found in the current directory."
    exit 1
fi
if [ ! -f "${SOURCE_GRAMMAR}" ]; then
    echo "Error: ${SOURCE_GRAMMAR} not found in the current directory."
    exit 1
fi
# Note: .env is optional, so we don't exit if it's not found.

# Create target directories if they don't exist
echo "Creating target directories (if they don't exist)..."
mkdir -p "${TARGET_BIN_DIR}"
mkdir -p "${TARGET_CONFIG_DIR}"
echo "Directories ensured."

# Move and set up the script
TARGET_SCRIPT_PATH="${TARGET_BIN_DIR}/${TARGET_SCRIPT_NAME}"
echo "Copying ${SOURCE_SCRIPT} to ${TARGET_SCRIPT_PATH}..."
cp "${SOURCE_SCRIPT}" "${TARGET_SCRIPT_PATH}"
echo "Making ${TARGET_SCRIPT_PATH} executable..."
chmod +x "${TARGET_SCRIPT_PATH}"
echo "Script installed."

# Move configuration files
TARGET_PROMPT_PATH="${TARGET_CONFIG_DIR}/${SOURCE_PROMPT}"
TARGET_GRAMMAR_PATH="${TARGET_CONFIG_DIR}/${SOURCE_GRAMMAR}"

echo "Copying ${SOURCE_PROMPT} to ${TARGET_PROMPT_PATH}..."
cp "${SOURCE_PROMPT}" "${TARGET_PROMPT_PATH}"
echo "Prompt file installed."

echo "Copying ${SOURCE_GRAMMAR} to ${TARGET_GRAMMAR_PATH}..."
cp "${SOURCE_GRAMMAR}" "${TARGET_GRAMMAR_PATH}"
echo "Grammar file installed."

# Copy v3.4 files if they exist
if [ -f "${SOURCE_PROMPT_V34}" ]; then
    TARGET_PROMPT_V34_PATH="${TARGET_CONFIG_DIR}/${SOURCE_PROMPT_V34}"
    echo "Copying ${SOURCE_PROMPT_V34} to ${TARGET_PROMPT_V34_PATH}..."
    cp "${SOURCE_PROMPT_V34}" "${TARGET_PROMPT_V34_PATH}"
    echo "v3.4 prompt file installed."
fi

if [ -f "${SOURCE_GRAMMAR_V34}" ]; then
    TARGET_GRAMMAR_V34_PATH="${TARGET_CONFIG_DIR}/${SOURCE_GRAMMAR_V34}"
    echo "Copying ${SOURCE_GRAMMAR_V34} to ${TARGET_GRAMMAR_V34_PATH}..."
    cp "${SOURCE_GRAMMAR_V34}" "${TARGET_GRAMMAR_V34_PATH}"
    echo "v3.4 grammar file installed."
fi

# Copy .env file if it exists
TARGET_ENV_PATH="${TARGET_CONFIG_DIR}/${SOURCE_ENV}"
if [ -f "${SOURCE_ENV}" ]; then
    echo "Copying ${SOURCE_ENV} to ${TARGET_ENV_PATH}..."
    cp "${SOURCE_ENV}" "${TARGET_ENV_PATH}"
    echo ".env file copied."
else
    echo "Info: ${SOURCE_ENV} not found in the current directory. Skipping copy."
fi

echo ""
echo "Installation complete!"
echo "You can now run the script using: ${TARGET_SCRIPT_NAME}"
echo "Ensure ${TARGET_BIN_DIR} is in your PATH."
echo "Configuration files are located in: ${TARGET_CONFIG_DIR}" 