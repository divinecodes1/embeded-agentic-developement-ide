import { ContainerModule } from "@theia/core/shared/inversify";
import { ConnectionHandler, RpcConnectionHandler } from "@theia/core/lib/common/messaging";
import { EsdService, ESD_SERVICE_PATH } from "../common/esd-service";
import { EsdServiceImpl } from "./esd-service";

// NOTE: registering the ESD gateway with @theia/ai-mcp is deliberately NOT wired
// up here. @theia/ai-mcp binds MCPServerManager in a way that neither a global
// BackendApplicationContribution nor a sibling ConnectionContainerModule can
// resolve, and both attempts crashed backend startup so the frontend routes were
// never registered and the portal served 404. The service implementation is kept
// in esd-mcp-registration.ts for a future attempt; nothing binds it, so it is
// inert. Do not bind it again without reproducing a working boot first.
export default new ContainerModule(bind => {
  bind(EsdServiceImpl).toSelf().inSingletonScope();
  bind(EsdService).toService(EsdServiceImpl);
  bind(ConnectionHandler).toDynamicValue(context =>
    new RpcConnectionHandler(ESD_SERVICE_PATH, () => context.container.get<EsdService>(EsdService))
  ).inSingletonScope();
});
