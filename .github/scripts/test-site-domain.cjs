"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { loadSiteDomain, validateSiteDomain } = require("./site-domain.cjs");

const config = loadSiteDomain();
const schema = require("../site-domain.schema.json");

test("Node generator keeps the checked legacy canonical during preparation", () => {
  assert.equal(
    config.canonicalOrigin,
    "https://rodri-oliveira-dev.github.io",
  );
  assert.equal(config.migrationTargetOrigin, "https://rodrioliveira.com");
  assert.equal(config.legacyOrigin, "https://rodri-oliveira-dev.github.io");
  assert.equal(config.hostingOrigin, "https://rodri-oliveira-dev.github.io");
});

test("Node reader rejects extra roles and unsafe origins", () => {
  assert.throws(() => validateSiteDomain({ ...config, extra: true }, schema));
  for (const origin of [
    "http://rodrioliveira.com",
    "https://rodrioliveira.com/",
    "https://rodrioliveira.com.attacker.example",
    "https://user@rodrioliveira.com",
    "https://rodrioliveira.com:443",
    "https://rodrioliveira.com/path",
  ]) {
    assert.throws(() =>
      validateSiteDomain({ ...config, canonicalOrigin: origin }, schema),
    );
  }
});
