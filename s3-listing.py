import boto3
import argparse
from botocore.exceptions import ClientError


def list_bucket_recursive(bucket_name, prefix, profile, output_file):
    """
    Recursively list all objects in an S3 bucket with their LastModified timestamp.
    """
    session = boto3.Session(profile_name=profile)
    s3 = session.client("s3")

    paginator = s3.get_paginator("list_objects_v2")

    # If output_file is provided, open it once
    file_handle = open(output_file, "w") if output_file else None

    try:
        for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
            if "Contents" not in page:
                continue

            for obj in page["Contents"]:
                key = obj["Key"]
                last_modified = obj["LastModified"]
                line = f"{last_modified} | {key}"

                if file_handle:
                    file_handle.write(line + "\n")
                else:
                    print(line)

    except ClientError as e:
        print(f"Error: {e}")

    finally:
        if file_handle:
            file_handle.close()


def main():
    parser = argparse.ArgumentParser(description="Recursively list S3 bucket contents with modified dates.")
    parser.add_argument("--bucket", required=True, help="S3 bucket name")
    parser.add_argument("--prefix", default="", help="Optional prefix (folder path)")
    parser.add_argument("--profile", default="default", help="AWS CLI profile name")
    parser.add_argument("--output", help="Optional output file path")

    args = parser.parse_args()

    list_bucket_recursive(args.bucket, args.prefix, args.profile, args.output)


if __name__ == "__main__":
    main()