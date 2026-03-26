#!/bin/bash
set -e

#SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_DIR="../python/ros2"
# Usage check
if [[ $# -ne 2 ]]; then
    echo "Usage: $0 <topics_file> <rosbag_path>"
    echo "  topics_file: text file with one ROS 2 topic per line (# for comments)"
    echo "  rosbag_path: path to the rosbag directory (must contain metadata.yaml)"
    exit 1
fi

TOPICS_FILE="$1"
ROSBAG_PATH="$2"

# Validate topics file
if [[ ! -f "$TOPICS_FILE" ]]; then
    echo "Error: topics file '$TOPICS_FILE' not found."
    exit 1
fi

if [[ ! -r "$TOPICS_FILE" ]]; then
    echo "Error: topics file '$TOPICS_FILE' is not readable."
    exit 1
fi

# Validate rosbag path
if [[ ! -d "$ROSBAG_PATH" ]]; then
    echo "Error: rosbag path '$ROSBAG_PATH' is not a directory."
    exit 1
fi

if [[ ! -f "$ROSBAG_PATH/metadata.yaml" ]]; then
    echo "Error: no metadata.yaml found in '$ROSBAG_PATH'. Is this a valid rosbag?"
    exit 1
fi

# Parse topics from file (skip empty lines and comments)
TOPICS=()
while IFS= read -r line || [[ -n "$line" ]]; do
    # Trim leading/trailing whitespace
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    # Skip empty lines and comments
    [[ -z "$line" || "$line" == \#* ]] && continue
    # Auto-prepend / if missing
    if [[ "$line" != /* ]]; then
        line="/$line"
    fi
    TOPICS+=("$line")
done < "$TOPICS_FILE"

if [[ ${#TOPICS[@]} -eq 0 ]]; then
    echo "Error: no valid topics found in '$TOPICS_FILE'."
    exit 1
fi

# Build comma-separated topics string
TOPICS_CSV=$(IFS=,; echo "${TOPICS[*]}")

echo "Extracting ${#TOPICS[@]} topic(s) from: $ROSBAG_PATH"
for topic in "${TOPICS[@]}"; do
    echo "  - $topic"
done

# Call the Python helper
python3 "$SCRIPT_DIR/rosbag_to_csv.py" "$ROSBAG_PATH" "$TOPICS_CSV"
