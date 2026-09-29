import { ContainerModule } from "@theia/core/shared/inversify";
import { ConnectionHandler, RpcConnectionHandler } from "@theia/core/lib/common/messaging";
import { EsdService, ESD_SERVICE_PATH } from "../common/esd-service";
import { EsdServiceImpl } from "./esd-service";

export default new ContainerModule(bind => {
  bind(EsdServiceImpl).toSelf().inSingletonScope();
  bind(EsdService).toService(EsdServiceImpl);
  bind(ConnectionHandler).toDynamicValue(context =>
    new RpcConnectionHandler(ESD_SERVICE_PATH, () => context.container.get<EsdService>(EsdService))
  ).inSingletonScope();
});
