import { ContainerModule } from "@theia/core/shared/inversify";
import { FrontendApplicationContribution, WidgetFactory, bindViewContribution } from "@theia/core/lib/browser";
import { WebSocketConnectionProvider } from "@theia/core/lib/browser/messaging";
import { EsdService, ESD_SERVICE_PATH } from "../common/esd-service";
import { EsdWidget, EsdViewContribution } from "./esd-widget";

export default new ContainerModule(bind => {
  bind(EsdService).toDynamicValue(context =>
    WebSocketConnectionProvider.createProxy<EsdService>(context.container, ESD_SERVICE_PATH)).inSingletonScope();
  bind(EsdWidget).toSelf();
  bind(WidgetFactory).toDynamicValue(context => ({ id: EsdWidget.ID,
    createWidget: () => context.container.get(EsdWidget) })).inSingletonScope();
  bindViewContribution(bind, EsdViewContribution);
  bind(FrontendApplicationContribution).toService(EsdViewContribution);
});
