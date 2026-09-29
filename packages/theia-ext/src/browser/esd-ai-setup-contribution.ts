import { inject, injectable } from "@theia/core/shared/inversify";
import type { FrontendApplicationContribution } from "@theia/core/lib/browser";
import { EsdAiSetup } from "../common/esd-ai-setup";

/**
 * Asks the backend to publish the ESD gateway to Theia's AI framework once this
 * frontend connection is up. The frontend triggers it because ai-mcp's server
 * manager is per-connection; it never learns the gateway URL or token.
 *
 * Every failure is swallowed into a log line. The AI tool list is an enhancement,
 * and taking down the workbench over it would repeat the startup crash this
 * portal already had.
 */
@injectable()
export class EsdAiSetupContribution implements FrontendApplicationContribution {
  @inject(EsdAiSetup) protected readonly setup!: EsdAiSetup;

  onStart(): void {
    this.setup.registerTools().then(result => {
      if (result.registered) {
        console.info(`[esd-ai] ESD tools registered with Theia AI as "${result.server}"`);
      } else {
        console.info(`[esd-ai] ESD tools not registered with Theia AI: ${result.reason}`);
      }
    }).catch((error: unknown) => {
      console.warn("[esd-ai] could not register ESD tools with Theia AI:", error);
    });
  }
}
