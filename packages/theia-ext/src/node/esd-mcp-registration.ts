import { inject, injectable } from "@theia/core/shared/inversify";
import { MCPServerManager } from "@theia/ai-mcp/lib/common/mcp-server-manager";
import type { EsdAiRegistration, EsdAiSetup } from "../common/esd-ai-setup";

/** Name the ESD gateway appears under in Theia's AI features. */
export const ESD_MCP_SERVER_NAME = "esd-ai";

@injectable()
export class EsdAiSetupImpl implements EsdAiSetup {
  // Resolved from the per-connection container, where @theia/ai-mcp binds it.
  @inject(MCPServerManager) protected readonly servers!: MCPServerManager;

  async registerTools(): Promise<EsdAiRegistration> {
    const serverUrl = process.env.ESD_MCP_URL;
    const serverAuthToken = process.env.ESD_MCP_TOKEN;
    // An unconfigured deployment is valid — the ESD panel reports it — so this
    // reports the reason instead of throwing. Nothing here may break startup.
    if (!serverUrl || !serverAuthToken) {
      return { registered: false, reason: "ESD_MCP_URL or ESD_MCP_TOKEN is not set" };
    }
    await this.servers.addOrUpdateServer({
      name: ESD_MCP_SERVER_NAME,
      serverUrl,
      // Omitting serverAuthTokenHeader makes ai-mcp send
      // `Authorization: Bearer <token>`, which is what the gateway validates.
      serverAuthToken,
      autostart: true,
    });
    return { registered: true, server: ESD_MCP_SERVER_NAME };
  }
}
