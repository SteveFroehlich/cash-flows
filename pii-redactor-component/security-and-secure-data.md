
## Secure data download setup
Uses Ephemeral RAM Disk Staging.

**Overview**

This workflow creates an isolated, in-memory storage volume (~/SecureRAM) for staging sensitive financial files prior to PII redaction and standardization. Storing raw files exclusively in volatile RAM prevents unredacted data from touching the physical SSD, bypassing APFS copy-on-write retention, Time Machine snapshots, and cross-user visibility.

**Security Architecture & Boundaries**

• Zero Physical Disk Writes: Allocates 512 MB (1048576 512-byte sectors) directly in system RAM. Data is irrecoverably wiped upon detachment or system reboot.
• User-Level Isolation: Mounts inside a 700-permission directory within the executing user's $HOME rather than /Volumes, enforcing strict Unix ownership (-o owners) and blocking access from other standard macOS user accounts.
• Metadata Suppression: Disables macOS Spotlight indexing (mdutil -i off) so file contents and names are never cached in system-wide search databases.

#### Setup

# 1. Create a private mount point inside your home folder
mkdir -m 700 ~/SecureRAM

# 2. Attach the raw RAM device without auto-mounting it to /Volumes
RAM_DEV=$(hdiutil attach -nomount ram://1048576)

# 3. Format it
newfs_hfs -v SecureRAM $RAM_DEV

# 4. Mount it directly to your private folder with ownership enforced
mount -t hfs -o owners,nosuid,nodev $RAM_DEV ~/SecureRAM

# 5. Disable Spotlight indexing so metadata never leaks
mdutil -i off ~/SecureRAM

#### Deletion

```
# Detach from the RAM disk:
hdiutil detach ~/SecureRAM

# Delete it
rmdir ~/SecureRAM
```
