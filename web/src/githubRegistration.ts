export type Registration = {
  url: string;
  manifest: {
    name: string;
    url: string;
    redirect_url: string;
    callback_urls: string[];
    hook_attributes?: { active: boolean; url?: string };
  };
};

export function registrationPayload(data: Registration, origin: string) {
  const action = new URL(data.url);
  const m = data.manifest;
  if (
    action.origin !== "https://github.com" ||
    action.pathname !== "/settings/apps/new" ||
    !action.searchParams.get("state") ||
    !m.url ||
    m.redirect_url !== origin + "/auth/setup" ||
    !m.callback_urls?.includes(origin + "/auth/callback")
  ) {
    throw Error(
      "GitHub setup is incomplete. Restart WhatShipped and try again.",
    );
  }
  // Allow a browser refresh to repair setup on an already-running server.
  // Only send the fields used by this read-only, polling integration.
  const value = JSON.stringify({
    name: m.name,
    url: m.url,
    redirect_url: m.redirect_url,
    callback_urls: m.callback_urls,
    public: false,
    default_permissions: {},
    default_events: [],
  });
  return { action: action.href, value };
}
