import test from "node:test";
import assert from "node:assert/strict";
import {
  registrationPayload,
  type Registration,
} from "../src/githubRegistration.ts";

const origin = "http://127.0.0.1:8788";
const action = "https://github.com/settings/apps/new?state=one-time-state";
const manifest: Registration["manifest"] = {
  name: "WhatShipped Local example",
  url: "https://github.com/Alfred768/WhatShipped",
  redirect_url: origin + "/auth/setup",
  callback_urls: [
    origin + "/auth/callback",
    "http://127.0.0.1:8787/auth/callback",
  ],
};

test("GitHub receives a private app with no webhook, even from a running older server", () => {
  for (const input of [
    manifest,
    { ...manifest, hook_attributes: { active: false } },
  ]) {
    const body = registrationPayload({ url: action, manifest: input }, origin);
    assert.equal(body.action, action);
    assert.deepEqual(JSON.parse(body.value), {
      ...manifest,
      public: false,
      default_permissions: {},
      default_events: [],
    });
  }
});

test("setup refuses missing URLs, wrong callbacks and missing state before posting", () => {
  for (const data of [
    { url: action, manifest: { ...manifest, url: "" } },
    { url: action, manifest: { ...manifest, callback_urls: [] } },
    {
      url: action,
      manifest: { ...manifest, redirect_url: origin + "/auth/callback" },
    },
    { url: "https://github.com/settings/apps/new", manifest },
    {
      url: "https://example.org/settings/apps/new?state=one-time-state",
      manifest,
    },
  ]) {
    assert.throws(
      () => registrationPayload(data, origin),
      /setup is incomplete/,
    );
  }
});
