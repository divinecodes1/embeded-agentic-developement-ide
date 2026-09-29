import { ContainerModule } from "@theia/core/shared/inversify";
import { ConnectionHandler, RpcConnectionHandler } from "@theia/core/lib/common/messaging";
import { ConnectionContainerModule } from "@theia/core/lib/node/messaging/connection-container-module";
import { EsdService, ESD_SERVICE_PATH } from "../common/esd-service";
import { EsdAiSetup, ESD_AI_SETUP_PATH } from "../common/esd-ai-setup";
import { EsdServiceImpl } from "./esd-service";
import { EsdAiSetupImpl } from "./esd-mcp-registration";

/**
 * Per-connection module. @theia/ai-mcp binds MCPServerManager inside a
 * ConnectionContainerModule, so anything that injects it must live in the same
 * child container — a global binding resolves to nothing and throws on startup.
 */
const esdAiConnectionModule = ConnectionContainerModule.create(({ bind, bindBackendService }) => {
  bind(EsdAiSetupImpl).toSelf().inSingletonScope();
  bind(EsdAiSetup).toService(EsdAiSetupImpl);
  bindBackendService(ESD_AI_SETUP_PATH, EsdAiSetup);
});

export default new ContainerModule(bind => {
  bind(EsdServiceImpl).toSelf().inSingletonScope();
  bind(EsdService).toService(EsdServiceImpl);
  bind(ConnectionHandler).toDynamicValue(context =>
    new RpcConnectionHandler(ESD_SERVICE_PATH, () => context.container.get<EsdService>(EsdService))
  ).inSingletonScope();
  bind(ConnectionContainerModule).toConstantValue(esdAiConnectionModule);
});
