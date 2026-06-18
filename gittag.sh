#!/bin/bash

# Fetch the latest tags from the remote
git fetch --tags

# Get the latest tag
latest_tag=$(git describe --tags `git rev-list --tags --max-count=1`)
echo "Latest tag: $latest_tag"

# Increment the patch number using awk
new_tag=$(echo $latest_tag | awk -F. '{printf "v%d.%d.%d", substr($1, 2), $2, $3+1}')
echo "New tag: $new_tag"

# Tag the current commit with the new tag
git tag $new_tag

# Push the new tag to the remote repository
git push origin $new_tag

echo "Created and pushed new tag: $new_tag"
