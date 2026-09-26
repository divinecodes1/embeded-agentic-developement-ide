/**
 * ESD AI VS Code Extension — entry point.
 * Activates the @esd chat participant and registers commands.
 */
import * as vscode from "vscode";
import { EsdChatParticipant } from "./participants/esdParticipant";

let participant: EsdChatParticipant | undefined;

export function activate(context: vscode.ExtensionContext): void {
  console.log("ESD AI extension activating...");

  // Register the @esd chat participant
  participant = new EsdChatParticipant(context);
  participant.register();

  // Register commands
  context.subscriptions.push(
    vscode.commands.registerCommand("esd-ai.showGateDashboard", () => {
      vscode.window.showInformationMessage(
        "ESD AI Gate Dashboard — coming in M1 (Sprint 3)"
      );
    }),
    vscode.commands.registerCommand("esd-ai.showTraceExplorer", () => {
      vscode.window.showInformationMessage(
        "ESD AI Trace Explorer — coming in M3 (Sprint 11)"
      );
    }),
    vscode.commands.registerCommand("esd-ai.runAllGates", () => {
      vscode.window.showInformationMessage(
        "Running all verification gates — coming in M1 (Sprint 3)"
      );
    })
  );

  console.log("ESD AI extension active.");
}

export function deactivate(): void {
  participant = undefined;
}
