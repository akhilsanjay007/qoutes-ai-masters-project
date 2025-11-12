#!/bin/sh
set -e

# Default backend URL (for docker-compose)
BACKEND_URL=${BACKEND_URL:-http://backend:8000}

# Extract hostname from BACKEND_URL for Host header
# Remove protocol (http:// or https://) and any path
BACKEND_HOST=$(echo "$BACKEND_URL" | sed -E 's|^https?://||' | sed -E 's|/.*$||')

# Substitute BACKEND_URL and BACKEND_HOST in nginx template
# Use sed to replace placeholders with actual values
# This avoids conflicts with nginx's $variables (like $host, $uri, etc.)
sed -e "s|\${BACKEND_URL}|${BACKEND_URL}|g" \
    -e "s|\${BACKEND_HOST}|${BACKEND_HOST}|g" \
    /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf

# Remove the template file so nginx entrypoint doesn't process it again
rm -f /etc/nginx/templates/default.conf.template

# Execute the default nginx entrypoint (it will start nginx with our processed config)
exec /docker-entrypoint.sh "$@"

