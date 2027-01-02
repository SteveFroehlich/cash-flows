read -r -p "Enter the agent username: " AGENT_USER

if [ -z "$AGENT_USER" ]; then
  echo "Error: Username cannot be empty."
  exit 1
fi

CONFIG_DIR="/Users/$AGENT_USER/.rd/lima/_config"

# 1. Create the directory structure if it doesn't exist yet
sudo mkdir -p "$CONFIG_DIR"

# 2. Write the mount restriction config
sudo tee "$CONFIG_DIR/override.yaml" > /dev/null << EOF
mounts:
  - location: "/Users/$AGENT_USER/repos"
    writable: true
EOF

# 3. Lock ownership to root so the agent user can read it, but cannot edit or delete it
sudo chown -R root:wheel "/Users/$AGENT_USER/.rd/lima"
sudo chmod 755 "$CONFIG_DIR"
sudo chmod 644 "$CONFIG_DIR/override.yaml"

echo "Configuration successfully applied for $AGENT_USER."
