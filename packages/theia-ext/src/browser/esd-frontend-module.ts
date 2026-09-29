import { ContainerModule } from "@theia/core/shared/inversify";
import { FrontendApplicationContribution, WidgetFactory, bindViewContribution } from "@theia/core/lib/browser";
import { WebSocketConnectionProvider } from "@theia/core/lib/browser/messaging";
import { EsdService, ESD_SERVICE_PATH } from "../common/esd-service";
import { EsdAiSetup, ESD_AI_SETUP_PATH } from "../common/esd-ai-setup";
import { EsdWidget, EsdViewContribution } from "./esd-widget";
import { EsdAiSetupContribution } from "./esd-ai-setup-contribution";

export default new ContainerModule(bind => {
  bind(EsdService).toDynamicValue(context =>
    WebSocketConnectionProvider.createProxy<EsdService>(context.container, ESD_SERVICE_PATH)).inSingletonScope();
  bind(EsdWidget).toSelf();
  bind(WidgetFactory).toDynamicValue(context => ({ id: EsdWidget.ID,
    createWidget: () => context.container.get(EsdWidget) })).inSingletonScope();
  bindViewContribution(bind, EsdViewContribution);
  bind(FrontendApplicationContribution).toService(EsdViewContribution);
  // Publishes the ESD tools to Theia's own AI chat; token stays on the backend.
  bind(EsdAiSetup).toDynamicValue(context =>
    WebSocketConnectionProvider.createProxy<EsdAiSetup>(context.container, ESD_AI_SETUP_PATH)).inSingletonScope();
  bind(EsdAiSetupContribution).toSelf().inSingletonScope();
  bind(FrontendApplicationContribution).toService(EsdAiSetupContribution);
});
