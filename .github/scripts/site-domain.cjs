"use strict";

// The Python validator is the CI gate; this reader keeps Node generators
// bound to the same versioned origin contract without an external dependency.
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "../..");
const CONFIG_PATH = path.join(ROOT, ".github/site-domain.json");
const SCHEMA_PATH = path.join(ROOT, ".github/site-domain.schema.json");
const ROLES = [
  "canonicalOrigin",
  "legacyOrigin",
  "hostingOrigin",
  "migrationTargetOrigin",
];

function exactOrigin(value) {
  if (typeof value !== "string") return false;
  try {
    const parsed = new URL(value);
    return (
      parsed.protocol === "https:" &&
      parsed.username === "" &&
      parsed.password === "" &&
      parsed.port === "" &&
      parsed.search === "" &&
      parsed.hash === "" &&
      parsed.href === value + "/"
    );
  } catch {
    return false;
  }
}

function validateSiteDomain(config, schema) {
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    throw new Error("Invalid site-domain configuration");
  }
  if (
    !schema ||
    schema.type !== "object" ||
    schema.additionalProperties !== false ||
    !Array.isArray(schema.required) ||
    !schema.properties ||
    typeof schema.properties !== "object"
  ) {
    throw new Error("Invalid site-domain schema");
  }
  for (const keys of [
    Object.keys(config),
    schema.required,
    Object.keys(schema.properties),
  ]) {
    if (
      keys.length !== ROLES.length ||
      !ROLES.every((role) => keys.includes(role))
    ) {
      throw new Error("Invalid site-domain roles");
    }
  }
  for (const role of ROLES) {
    const rule = schema.properties[role];
    if (
      !rule ||
      rule.type !== "string" ||
      !exactOrigin(rule.const) ||
      config[role] !== rule.const
    ) {
      throw new Error("Invalid site-domain origin");
    }
  }
  return config;
}

function loadSiteDomain(configPath = CONFIG_PATH, schemaPath = SCHEMA_PATH) {
  try {
    const config = JSON.parse(fs.readFileSync(configPath, "utf8"));
    const schema = JSON.parse(fs.readFileSync(schemaPath, "utf8"));
    return validateSiteDomain(config, schema);
  } catch {
    throw new Error("Invalid site-domain configuration");
  }
}

module.exports = { loadSiteDomain, validateSiteDomain };
