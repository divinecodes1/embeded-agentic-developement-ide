export const ESD_AI_SETUP_PATH = "/services/esd-ai-setup";
export const EsdAiSetup = Symbol("EsdAiSetup");

export interface EsdAiRegistration {
  registered: boolean;
  /** Name the gateway was registered under, when it was. */
  server?: string;
  /** Why registration did not happen, when it did not. */
  reason?: string;
}

/**
 * Publishes the ESD MCP gateway to Theia's AI framework.
 *
 * This is a per-connection service on purpose: @theia/ai-mcp binds
 * MCPServerManager inside a ConnectionContainerModule, so one manager exists per
 * frontend connection and each one needs the gateway registered separately. The
 * frontend triggers it but never sees the URL or the token — both are read from
 * the server environment on the backend side.
 */
export interface EsdAiSetup {
  registerTools(): Promise<EsdAiRegistration>;
}
