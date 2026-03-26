#!/bin/bash
set -e

# Usage check
if [[ $# -ne 2 ]]; then
    echo "Usage: $0 <topics_file> <output_dir>"
    echo "  topics_file: text file with one ROS 2 topic per line (# for comments)"
    echo "  output_dir:  directory where the rosbag will be saved"
    exit 1
fi

TOPICS_FILE="$1"
OUTPUT_DIR="$2"

# Validate topics file
if [[ ! -f "$TOPICS_FILE" ]]; then
    echo "Error: topics file '$TOPICS_FILE' not found."
    exit 1
fi

if [[ ! -r "$TOPICS_FILE" ]]; then
    echo "Error: topics file '$TOPICS_FILE' is not readable."
    exit 1
fi

# Create output directory if needed
mkdir -p "$OUTPUT_DIR"

# Parse topics from file (skip empty lines and comments)
TOPICS=()
while IFS= read -r line || [[ -n "$line" ]]; do
    # Trim leading/trailing whitespace
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    # Skip empty lines and comments
    [[ -z "$line" || "$line" == \#* ]] && continue
    TOPICS+=("$line")
done < "$TOPICS_FILE"

if [[ ${#TOPICS[@]} -eq 0 ]]; then
    echo "Error: no valid topics found in '$TOPICS_FILE'."
    exit 1
fi

# Generate timestamped bag name
BAG_NAME="rosbag2_$(date +%Y%m%d_%H%M%S)"
BAG_PATH="${OUTPUT_DIR}/${BAG_NAME}"

echo "Recording ${#TOPICS[@]} topic(s) to: $BAG_PATH"
for topic in "${TOPICS[@]}"; do
    echo "  - $topic"
done

ros2 bag record -o "$BAG_PATH" "${TOPICS[@]}"