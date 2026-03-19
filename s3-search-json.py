import boto3
import gzip
import io
import json
import argparse
import sys


def decompress_gz_file(gz_bytes):
    """Stream and recursively decompress gzipped files."""
    try:
        with gzip.GzipFile(fileobj=gz_bytes, mode='rb') as gz_ref:
            decompressed_data = b""
            while chunk := gz_ref.read(1024 * 1024):  # 1MB chunks
                decompressed_data += chunk

        # Check for nested gzip (magic bytes 1F 8B)
        if decompressed_data[:2] == b'\x1f\x8b':
            return decompress_gz_file(io.BytesIO(decompressed_data))

        return decompressed_data.decode('utf-8', errors='replace')

    except Exception:
        return None


def search_json_lines(content, keyword):
    """Process decompressed content where each line is a JSON object."""
    results = []

    for line_number, line in enumerate(content.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue

        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            print(f"Skipping invalid JSON on line {line_number}")
            continue

        obj_str = json.dumps(obj, indent=2)

        if keyword in obj_str:
            results.append((line_number, obj))

    return results


def search_in_gzipped_s3(bucket_name, folder_prefix, keyword, common_prefix,
                         profile, stop_after_first):
    # Use AWS profile
    session = boto3.Session(profile_name=profile)
    s3 = session.client('s3')

    results = []
    processed_files = 0
    total_files = 0
    continuation_token = None

    while True:
        # Paginated S3 listing
        if continuation_token:
            response = s3.list_objects_v2(
                Bucket=bucket_name,
                Prefix=folder_prefix,
                ContinuationToken=continuation_token
            )
        else:
            response = s3.list_objects_v2(
                Bucket=bucket_name,
                Prefix=folder_prefix
            )

        if 'Contents' not in response:
            break

        total_files += len(response['Contents'])

        for obj in response['Contents']:
            file_key = obj['Key']
            filename = file_key.split("/")[-1]

            # Only process matching .gz files
            if not filename.startswith(common_prefix) or not filename.endswith(".gz"):
                continue

            processed_files += 1
            print(f"Processing file {processed_files}/{total_files}: {filename}")

            # Download from S3
            file_obj = s3.get_object(Bucket=bucket_name, Key=file_key)
            gz_bytes = io.BytesIO(file_obj['Body'].read())

            # Decompress (handles nested gzip)
            content = decompress_gz_file(gz_bytes)
            if content is None:
                print(f"Skipping {filename}: Unable to fully decompress.")
                continue

            # Search NDJSON lines
            matches = search_json_lines(content, keyword)
            if matches:
                for line_number, obj in matches:
                    results.append(
                        (file_key, line_number, json.dumps(obj, indent=2))
                    )

                    if stop_after_first:
                        print("\nStopping early because --stop-after-first was set.")
                        return results

        # Continue pagination
        if response.get('NextContinuationToken'):
            continuation_token = response['NextContinuationToken']
        else:
            break

    print(f"Processed {processed_files} out of {total_files} files.")
    return results


# -----------------------------
# Main Entry Point
# -----------------------------
if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Search NDJSON inside gzipped S3 files."
    )

    parser.add_argument(
        "--bucket",
        default="my-default-bucket",
        help="S3 bucket name (default: my-default-bucket)"
    )

    parser.add_argument(
        "--prefix",
        required=True,
        help="S3 folder prefix"
    )

    parser.add_argument(
        "--keyword",
        required=True,
        help="Keyword to search for"
    )

    parser.add_argument(
        "--common-prefix",
        required=True,
        help="Common filename prefix (e.g., 'logs_')"
    )

    parser.add_argument(
        "--profile",
        default="default",
        help="AWS CLI profile name (default: 'default')"
    )

    parser.add_argument(
        "--output",
        help="Optional output file path (e.g., results.json). If omitted, results print to console."
    )

    parser.add_argument(
        "--stop-after-first",
        action="store_true",
        help="Stop processing as soon as the first matching JSON object is found"
    )

    # If no args at all, show help
    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(0)

    args = parser.parse_args()

    results = search_in_gzipped_s3(
        args.bucket,
        args.prefix,
        args.keyword,
        args.common_prefix,
        args.profile,
        args.stop_after_first
    )

    # No matches
    if not results:
        print("\nNo matches found.")
        sys.exit(0)

    # Write results to file
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(
                [
                    {"file": fk, "line": ln, "object": json.loads(obj_str)}
                    for fk, ln, obj_str in results
                ],
                f,
                indent=2
            )
        print(f"\nResults written to {args.output}")

    else:
        # Print results to console
        print("\nMatches:")
        for fk, ln, obj_str in results:
            print(f"\nFile: {fk} (line {ln})")
            print(obj_str)