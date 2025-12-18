#!/usr/bin/env python3
import boto3
import argparse
import csv
import sys

def list_instances(profile, region):
    session = boto3.Session(profile_name=profile, region_name=region)
    ec2 = session.client("ec2")

    reservations = ec2.describe_instances()["Reservations"]

    results = []
    for res in reservations:
        account_id = res.get("OwnerId", "")
        for inst in res["Instances"]:
            iid = inst["InstanceId"]
            private_ip = inst.get("PrivateIpAddress", "")
            public_ip = inst.get("PublicIpAddress", "")
            hostname = inst.get("PrivateDnsName", "")

            # Optional: include Name tag if present
            name_tag = ""
            if "Tags" in inst:
                for tag in inst["Tags"]:
                    if tag["Key"] == "Name":
                        name_tag = tag["Value"]

            results.append({
                "AccountId": account_id,
                "InstanceId": iid,
                "Name": name_tag,
                "PrivateIP": private_ip,
                "PublicIP": public_ip,
                "Hostname": hostname
            })
    return results

def main():
    parser = argparse.ArgumentParser(description="List EC2 instance IDs, IPs, hostnames, and account ID")
    parser.add_argument("--profile", required=True, help="AWS profile name")
    parser.add_argument("--region", default="us-east-1", help="AWS region")
    parser.add_argument("--output", help="Optional output CSV file path")
    args = parser.parse_args()

    instances = list_instances(args.profile, args.region)

    fieldnames = ["AccountId", "InstanceId", "Name", "PrivateIP", "PublicIP", "Hostname"]

    if args.output:
        try:
            with open(args.output, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(instances)
            print(f"✅ Results written to {args.output}")
        except Exception as e:
            print(f"❌ Error writing to file: {e}")
            sys.exit(1)
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(instances)

if __name__ == "__main__":
    main()