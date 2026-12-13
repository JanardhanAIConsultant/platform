import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { PlatformApp } from "./lib";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <PlatformApp />
  </StrictMode>,
);
