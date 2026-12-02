"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { loadSiteDomain, validateSiteDomain } = require("./site-domain.cjs");

const config = loadSiteDomain();
const schema = require("../site-domain.schema.json");

test("Node generator uses the checked legacy canonical origin", () => {
  assert.equal(
    config.canonicalOrigin,
    "https://rodri-oliveira-dev.github.io",
  );
  assert.equal(config.migrationTargetOrigin, "https://rodrioliveira.com");
});

test("Node reader rejects extra roles and unsafe origins", () => {
  assert.throws(() => validateSiteDomain({ ...config, extra: true }, schema));
  for (const origin of [
    "http://rodri-oliveira-dev.github.io",
    "https://rodri-oliveira-dev.github.io/",
    "https://rodri-oliveira-dev.github.io.attacker.example",
    "https://user@rodri-oliveira-dev.github.io",
    "https://rodri-oliveira-dev.github.io:443",
    "https://rodri-oliveira-dev.github.io/path",
  ]) {
    assert.throws(() =>
      validateSiteDomain({ ...config, canonicalOrigin: origin }, schema),
    );
  }
});
