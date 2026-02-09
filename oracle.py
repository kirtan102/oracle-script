import oci
import time
import sys
import random  # <--- Added for safety
from oci.config import from_file

# ==========================================
#       YOUR CONFIGURATION
# ==========================================

# 1. SSH Public Key (CRITICAL STEP)
#    Delete the text below and PASTE the result from your ssh-keygen command.
#    It must start with "ssh-rsa"
SSH_KEY = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC1FbXzd/QECOpWkLQ8jfiLeJp3HOkFoBaCO5/5l3w/+6itPvWwXnm+3byAuNJKwXLacl8nVehOGV00Z2Y+Ru+zjrM3mpjwsWSLiTwG2ef8THifx3cF2zFsQOS+J/DqjI3AjJyV6FEErQQAOpkmMqNdw8vym2Itj0LjyR+oOQghi9RjUDf1LVSkX3o7I/eNSgKN1/ofvHlsr9DYHPDobX4Vd2pXqIbfZYS4LhqyV/PyBCEBfDiWtTuZP5eiBHw/s7bOp8XH/QZgS7kb7Ha0ADCmAbJdsYwGQV74OT2ayJBmdPPONgwJOQpZRTYCJuQLogV0nIaLYlfgLIWDna0NPuPX"

# 2. Your IDs (Preserved from your previous message)
COMPARTMENT_ID = "ocid1.tenancy.oc1..aaaaaaaaxpbo7icxbu4gytqejympdowiny2kxz63kppal47tylpof2iz76oa"
SUBNET_ID = "ocid1.subnet.oc1.ap-mumbai-1.aaaaaaaadbltjakj2dxolcqck2alpfa6duaqxrdgyurwt7r3a56quw47duwa"
AVAILABILITY_DOMAIN = "FWRp:AP-MUMBAI-1-AD-1"

# 3. Instance Details (4 CPUs, 24GB RAM, 200GB Storage)
SHAPE = "VM.Standard.A1.Flex"
BOOT_VOLUME_SIZE = 200
OCPUS = 4
MEMORY_GB = 24

# ==========================================

def get_ubuntu_image(compute_client):
    """Finds the latest Ubuntu 22.04 Aarch64 Image"""
    # Note: We comment this out to keep the output clean
    # print("Searching for Ubuntu 22.04 Aarch64 image...")
    try:
        images = oci.pagination.list_call_get_all_results(
            compute_client.list_images,
            compartment_id=COMPARTMENT_ID,
            operating_system="Canonical Ubuntu",
            operating_system_version="22.04",
            shape=SHAPE
        ).data
        
        # Sort to get the newest image
        images.sort(key=lambda x: x.time_created, reverse=True)
        if images:
            # print(f"Found Image: {images[0].display_name}")
            return images[0].id
    except Exception as e:
        print(f"Error finding image: {e}")
    
    print("Error: Could not find Ubuntu 22.04 image. Check your Region/Connection.")
    sys.exit(1)

def launch_instance():
    # Check if user forgot to paste key
    if "PASTE_YOUR" in SSH_KEY:
        print("\n[ERROR] You forgot to paste your SSH Key inside the script!")
        print("Please edit 'oracle.py' and paste the text starting with 'ssh-rsa'.\n")
        sys.exit(1)

    try:
        # Load config from ~/.oci/config
        config = from_file(profile_name="DEFAULT")
        compute_client = oci.core.ComputeClient(config)
        
        image_id = get_ubuntu_image(compute_client)

        print(f"[{time.strftime('%H:%M:%S')}] Attempting launch (4 CPU, 24GB RAM, 200GB Disk)...")

        launch_instance_details = oci.core.models.LaunchInstanceDetails(
            display_name="Server-Auto",
            compartment_id=COMPARTMENT_ID,
            availability_domain=AVAILABILITY_DOMAIN,
            shape=SHAPE,
            metadata={
                "ssh_authorized_keys": SSH_KEY
            },
            shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
                ocpus=OCPUS,
                memory_in_gbs=MEMORY_GB
            ),
            source_details=oci.core.models.InstanceSourceViaImageDetails(
                source_type="image",
                image_id=image_id,
                boot_volume_size_in_gbs=BOOT_VOLUME_SIZE 
            ),
            create_vnic_details=oci.core.models.CreateVnicDetails(
                subnet_id=SUBNET_ID,
                assign_public_ip=True
            )
        )

        response = compute_client.launch_instance(launch_instance_details)
        print("\nSUCCESS! Instance created.")
        print(f"Instance ID: {response.data.id}")
        return True

    except oci.exceptions.ServiceError as e:
        if e.status == 500 and "Out of capacity" in str(e):
            # We don't print "Retrying in 60s" anymore because the time is random now
            print(f"[{time.strftime('%H:%M:%S')}] Out of capacity.")
        elif e.status == 429:
            print("Too many requests. Sleeping 5 minutes...")
            time.sleep(300)
        elif e.status == 401:
             print("\n[AUTH ERROR] The script cannot read your API Key.")
             print("Check ~/.oci/config and make sure 'key_file' points to your .pem file.")
             sys.exit(1)
        elif e.status == 404:
             print("\n[ERROR] Invalid ID.")
             print("Double check that your Compartment ID and Subnet ID are correct.")
             sys.exit(1)
        else:
            print(f"Error: {e}")
        return False
    except Exception as e:
        print(f"Critical Error: {e}")
        return True

if __name__ == "__main__":
    print("--- Oracle Instance Auto-Claimer (Safe Mode) ---")
    print("Press Ctrl+C to stop.")
    
    found = False
    while not found:
        found = launch_instance()
        if not found:
            # --- SAFETY UPDATE: Random "Jitter" Sleep ---
            # Randomly wait between 70 and 130 seconds
            # This makes the script look human and avoids bans
            wait_time = random.randint(70, 130)
            print(f"Waiting {wait_time} seconds...")
            time.sleep(wait_time)
