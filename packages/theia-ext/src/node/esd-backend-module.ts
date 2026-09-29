import { ContainerModule } from "@theia/core/shared/inversify";
import { ConnectionHandler, RpcConnectionHandler } from "@theia/core/lib/common/messaging";
import { BackendApplicationContribution } from "@theia/core/lib/node";
import { EsdService, ESD_SERVICE_PATH } from "../common/esd-service";
import { EsdServiceImpl } from "./esd-service";
import { EsdMcpRegistration } from "./esd-mcp-registration";

export default new ContainerModule(bind => {
  bind(EsdServiceImpl).toSelf().inSingletonScope();
  bind(EsdService).toService(EsdServiceImpl);
  bind(ConnectionHandler).toDynamicValue(context =>
    new RpcConnectionHandler(ESD_SERVICE_PATH, () => context.container.get<EsdService>(EsdService))
  ).inSingletonScope();
  // Publishes the ESD tools to Theia's own AI chat, token kept server-side.
  bind(EsdMcpRegistration).toSelf().inSingletonScope();
  bind(BackendApplicationContribution).toService(EsdMcpRegistration);
});
