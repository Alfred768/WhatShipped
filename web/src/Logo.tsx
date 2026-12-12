import { GitBranch } from "lucide-react";

export function Logo() {
  return (
    <div className="logo">
      <GitBranch size={24} strokeWidth={1.8} />
      WhatShipped
    </div>
  );
}
