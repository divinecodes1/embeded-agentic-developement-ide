import { inject, injectable } from "@theia/core/shared/inversify";
import type { BackendApplicationContribution } from "@theia/core/lib/node";
import { MCPServerManager } from "@theia/ai-mcp/lib/common/mcp-server-manager";

/** Name the ESD gateway appears under in Theia's AI features. */
export const ESD_MCP_SERVER_NAME = "esd-ai";

/**
 * Registers the ESD MCP gateway with Theia's AI framework, so the built-in AI
 * chat can call the same 30 verification tools the ESD panel uses.
 *
 * This runs in the **backend** on purpose. ai-mcp can also be configured through
 * the `ai-features.mcp.mcpServers` preference, but a preference is frontend state
 * and would put the bearer token in the browser. Registering here keeps the token
 * in the server environment, which is the same boundary esd-service.ts maintains.
 */
@injectable()
export class EsdMcpRegistration implements BackendApplicationContribution {
  @inject(MCPServerManager) protected readonly servers!: MCPServerManager;

  async onStart(): Promise<void> {
    const serverUrl = process.env.ESD_MCP_URL;
    const serverAuthToken = process.env.ESD_MCP_TOKEN;
    // Absent configuration is a valid deployment (the panel reports it), so this
    // stays quiet rather than failing backend startup — an exception here would
    // take down the whole portal, which is the failure mode we just fixed.
    if (!serverUrl || !serverAuthToken) {
      console.info("[esd-ai] ESD_MCP_URL or ESD_MCP_TOKEN unset; "
        + "the ESD tools are not registered with Theia AI.");
      return;
    }
    try {
      await this.servers.addOrUpdateServer({
        name: ESD_MCP_SERVER_NAME,
        serverUrl,
        // Omitting serverAuthTokenHeader makes ai-mcp send
        // `Authorization: Bearer <token>`, which is what the gateway validates.
        serverAuthToken,
        autostart: true,
      });
      console.info(`[esd-ai] registered ${ESD_MCP_SERVER_NAME} with Theia AI at ${serverUrl}`);
    } catch (error) {
      console.error("[esd-ai] could not register the ESD MCP gateway with Theia AI:", error);
    }
  }
}
