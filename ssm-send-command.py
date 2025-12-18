#!/usr/bin/env python3
import boto3
import argparse
import time
import sys
from botocore.exceptions import ClientError

def run_ssm_command(profile, region, instance_ids, linux_cmd, windows_cmd):
    session = boto3.Session(profile_name=profile, region_name=region)
    ec2 = session.client("ec2")
    ssm = session.client("ssm")

    # Describe instances to detect OS
    reservations = ec2.describe_instances(InstanceIds=instance_ids)["Reservations"]
    for res in reservations:
        for inst in res["Instances"]:
            iid = inst["InstanceId"]
            platform = inst.get("Platform", "linux")  # "windows" if Windows, else assume Linux

            if platform == "windows":
                doc = "AWS-RunPowerShellScript"
                cmd = windows_cmd
            else:
                doc = "AWS-RunShellScript"
                cmd = linux_cmd

            print(f"➡️ Sending to {iid} ({platform}) with {doc}")

            try:
                resp = ssm.send_command(
                    InstanceIds=[iid],
                    DocumentName=doc,
                    Parameters={"commands": [cmd]},
                    Comment=f"Run command on {platform} EC2"
                )
                cmd_id = resp["Command"]["CommandId"]
                print(f"✅ CommandId: {cmd_id}")

                time.sleep(5)
                inv = ssm.list_command_invocations(CommandId=cmd_id, Details=True)
                for ci in inv["CommandInvocations"]:
                    print(f"🖥️ {ci['InstanceId']} → {ci['Status']}")
                    print(ci["CommandPlugins"][0].get("Output", ""), "\n")
            except ClientError as e:
                 print(f"❌ Failed on {iid}: {e}")
                 continue

def main():
    parser = argparse.ArgumentParser(description="Run SSM command on EC2s")
    parser.add_argument("--profile", required=True, help="AWS profile name")
    parser.add_argument("--region", default="us-east-1", help="AWS region")
    parser.add_argument("--instances-file", required=True, help="Path to text file with instance IDs")
    parser.add_argument("--linux-cmd", required=True, help="Command to run on Linux EC2s")
    parser.add_argument("--windows-cmd", required=True, help="Command to run on Windows EC2s")
    args = parser.parse_args()

    # Read instance IDs from file
    try:
        with open(args.instances_file, "r") as f:
            instance_ids = [line.strip() for line in f if line.strip()]
    except Exception as e:
        print(f"❌ Error reading instance file: {e}")
        sys.exit(1)

    run_ssm_command(args.profile, args.region, instance_ids, args.linux_cmd, args.windows_cmd)

if __name__ == "__main__":
    main()