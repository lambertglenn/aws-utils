import boto3
import argparse
from botocore.exceptions import ClientError


def list_bucket_recursive(bucket_name, prefix, profile):
    """
    Recursively list all objects in an S3 bucket with their LastModified timestamp.
    """
    # Use the AWS profile provided by the user
    session = boto3.Session(profile_name=profile)
    s3 = session.client("s3")

    paginator = s3.get_paginator("list_objects_v2")

    try:
        for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
            if "Contents" not in page:
                continue

            for obj in page["Contents"]:
                key = obj["Key"]
                last_modified = obj["LastModified"]
                print(f"{last_modified}  |  {key}")

    except ClientError as e:
        print(f"Error: {e}")


def main():
    parser = argparse.ArgumentParser(description="Recursively list S3 bucket contents with modified dates.")
    parser.add_argument("--bucket", required=True, help="S3 bucket name")
    parser.add_argument("--prefix", default="", help="Optional prefix (folder path)")
    parser.add_argument("--profile", default="default", help="AWS CLI profile name")

    args = parser.parse_args()

    list_bucket_recursive(args.bucket, args.prefix, args.profile)


if __name__ == "__main__":
    main()