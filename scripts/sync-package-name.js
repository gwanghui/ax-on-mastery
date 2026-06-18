#!/usr/bin/env node

const fs = require('fs');
const path = require('path');

// Read root package.json
const rootPkgPath = path.join(__dirname, '../package.json');
const rootPkg = JSON.parse(fs.readFileSync(rootPkgPath, 'utf8'));

// Read frontend package.json
const frontendPkgPath = path.join(__dirname, '../src/frontend/react-app/package.json');
const frontendPkg = JSON.parse(fs.readFileSync(frontendPkgPath, 'utf8'));

// Sync name and version
let updated = false;

if (frontendPkg.name !== rootPkg.name) {
  frontendPkg.name = rootPkg.name;
  updated = true;
  console.log(`✓ Synced frontend package name to: ${rootPkg.name}`);
}

if (frontendPkg.version !== rootPkg.version) {
  frontendPkg.version = rootPkg.version;
  updated = true;
  console.log(`✓ Synced frontend package version to: ${rootPkg.version}`);
}

if (updated) {
  fs.writeFileSync(frontendPkgPath, JSON.stringify(frontendPkg, null, 2) + '\n');
  console.log('✓ Frontend package.json updated successfully');
} else {
  console.log('✓ Frontend package.json already in sync');
}