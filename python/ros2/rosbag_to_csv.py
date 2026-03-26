#!/usr/bin/env python3
"""Extract topics from a ROS 2 rosbag (SQLite3/CDR) and write each to a CSV file."""

import csv
import importlib
import os
import sys

import rosbag2_py
from rclpy.serialization import deserialize_message


def get_message_class(type_name: str):
    """Dynamically import a ROS 2 message class from its type string.

    Handles both forms:
      'ar_interfaces/msg/VehicleState' (3-part, from bag metadata)
      'geometry_msgs/Vector3'          (2-part, from get_fields_and_field_types)
    """
    parts = type_name.split("/")
    if len(parts) == 3:
        # e.g. ar_interfaces/msg/VehicleState
        module_path = f"{parts[0]}.{parts[1]}"
        class_name = parts[2]
    elif len(parts) == 2:
        # e.g. geometry_msgs/Vector3 -> geometry_msgs.msg.Vector3
        module_path = f"{parts[0]}.msg"
        class_name = parts[1]
    else:
        raise ValueError(f"Unexpected message type format: '{type_name}'")
    module = importlib.import_module(module_path)
    return getattr(module, class_name)


def flatten_fields(msg_class, prefix=""):
    """Recursively flatten a message class into a list of dot-separated leaf field names."""
    fields = []
    slot_names = msg_class.get_fields_and_field_types()
    for name, type_str in slot_names.items():
        full_name = f"{prefix}{name}" if not prefix else f"{prefix}.{name}"
        # Check if this is a nested message type (contains '/')
        if "/" in type_str:
            # Strip any sequence<> wrapper
            inner_type = type_str
            if inner_type.startswith("sequence<") and inner_type.endswith(">"):
                # Arrays of messages - treat as opaque string
                fields.append(full_name)
                continue
            nested_class = get_message_class(inner_type)
            fields.extend(flatten_fields(nested_class, full_name))
        else:
            fields.append(full_name)
    return fields


def extract_values(msg, field_names):
    """Extract leaf field values from a deserialized message following the flattened field list."""
    values = []
    for field_path in field_names:
        parts = field_path.split(".")
        obj = msg
        for part in parts:
            obj = getattr(obj, part)
        values.append(obj)
    return values


def main():
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <rosbag_path> <topic1,topic2,...>", file=sys.stderr)
        sys.exit(1)

    rosbag_path = sys.argv[1]
    requested_topics = sys.argv[2].split(",")

    # Open the bag
    storage_options = rosbag2_py.StorageOptions(uri=rosbag_path, storage_id="sqlite3")
    converter_options = rosbag2_py.ConverterOptions(
        input_serialization_format="cdr", output_serialization_format="cdr"
    )
    reader = rosbag2_py.SequentialReader()
    reader.open(storage_options, converter_options)

    # Build topic -> type mapping from bag metadata
    topic_type_map = {}
    for topic_info in reader.get_all_topics_and_types():
        topic_type_map[topic_info.name] = topic_info.type

    # Validate requested topics
    valid_topics = []
    for topic in requested_topics:
        if topic in topic_type_map:
            valid_topics.append(topic)
        else:
            print(f"Warning: topic '{topic}' not found in rosbag, skipping.", file=sys.stderr)

    if not valid_topics:
        print("Error: none of the requested topics exist in the rosbag.", file=sys.stderr)
        sys.exit(1)

    # Prepare message classes, field names, and CSV writers
    msg_classes = {}
    field_names = {}
    csv_files = {}
    csv_writers = {}
    row_counts = {}

    for topic in valid_topics:
        msg_type = topic_type_map[topic]
        msg_cls = get_message_class(msg_type)
        msg_classes[topic] = msg_cls
        field_names[topic] = flatten_fields(msg_cls)
        row_counts[topic] = 0

        # Sanitize topic name for filename: /vehicle_state -> vehicle_state
        sanitized = topic.replace("/", "_").strip("_")
        csv_path = os.path.join(rosbag_path, f"{sanitized}.csv")

        f = open(csv_path, "w", newline="")
        writer = csv.writer(f)
        writer.writerow(["timestamp"] + field_names[topic])
        csv_files[topic] = (f, csv_path)
        csv_writers[topic] = writer

    # Read all messages in a single pass
    while reader.has_next():
        topic_name, data, timestamp = reader.read_next()
        if topic_name not in csv_writers:
            continue
        msg = deserialize_message(data, msg_classes[topic_name])
        values = extract_values(msg, field_names[topic_name])
        csv_writers[topic_name].writerow([timestamp] + values)
        row_counts[topic_name] += 1

    # Close files and print summary
    print("\nCSV files generated:")
    for topic in valid_topics:
        f, csv_path = csv_files[topic]
        f.close()
        print(f"  {csv_path}  ({row_counts[topic]} rows)")


if __name__ == "__main__":
    main()
