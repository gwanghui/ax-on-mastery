import { SelectProps } from "@cloudscape-design/components";
import { Workspace, KeyValueType } from "../../API";
import { OpenSearchWorkspaceCreateInput } from "../types";
import { EmbeddingsModelHelper } from "./embeddings-model-helper";
import { OptionsHelper } from "./options-helper";

/**
 * Convert snake_case to camelCase
 */
const snakeToCamel = (str: string): string =>
  str.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase());

/**
 * Convert KeyValueType[] to object with camelCase keys
 * Intelligently parses string values to appropriate types
 */
const keyValueArrayToObject = (
  arr: Array<KeyValueType | null> | null | undefined
): Record<string, any> => {
  if (!arr) return {};
  const obj: Record<string, any> = {};
  arr.forEach((item) => {
    if (item && item.key) {
      const camelKey = snakeToCamel(item.key);
      const stringValue = item.value;

      // Handle boolean values
      if (stringValue === "true" || stringValue === "True") {
        obj[camelKey] = true;
      } else if (stringValue === "false" || stringValue === "False") {
        obj[camelKey] = false;
      } else if (stringValue === "1" && (camelKey.includes("enable") || camelKey.includes("use"))) {
        // Special case: "1" in boolean-like fields
        obj[camelKey] = true;
      } else if (stringValue === "0" && (camelKey.includes("enable") || camelKey.includes("use"))) {
        // Special case: "0" in boolean-like fields
        obj[camelKey] = false;
      } else {
        // Try to parse as number
        const numValue = Number(stringValue);
        if (!isNaN(numValue) && stringValue.trim() !== "" && /^-?\d+\.?\d*$/.test(stringValue.trim())) {
          // It's a valid number: use integer if it's a whole number, float otherwise
          obj[camelKey] = Number.isInteger(numValue) ? parseInt(stringValue) : numValue;
        } else {
          // Keep as string
          obj[camelKey] = stringValue;
        }
      }
    }
  });
  return obj;
};

/**
 * Helper class for duplicating workspaces
 */
export abstract class WorkspaceDuplicationHelper {
  /**
   * Append copy suffix to workspace name based on locale
   * @param name Original workspace name
   * @param locale i18n locale (e.g., "en", "ko")
   * @returns Name with suffix appended
   */
  static appendCopySuffix(name: string, locale: string = "en"): string {
    const suffix = locale === "ko" ? "-복사본" : "-copy";
    return `${name}${suffix}`;
  }

  /**
   * Export keyValueArrayToObject for use in components
   */
  static keyValueArrayToObject = keyValueArrayToObject;

  /**
   * Transform a Workspace API object to OpenSearchWorkspaceCreateInput form structure
   * @param workspace Source workspace from API
   * @param locale i18n locale for name suffix
   * @param languageList Optional language list for proper label mapping
   * @returns Partial form input data
   */
  static transformWorkspaceToOpenSearchInput(
    workspace: Workspace,
    locale: string = "en",
    languageList?: Array<{ value: string; label: string }>
  ): Partial<OpenSearchWorkspaceCreateInput> {
    try {
      console.log("[WorkspaceDuplication] Starting transformation");
      console.log("[WorkspaceDuplication] Workspace:", workspace);
      console.log("[WorkspaceDuplication] Locale:", locale);

      // Create embeddings model SelectOption
      const embeddingsModel =
        workspace.embeddingsModelProvider && workspace.embeddingsModelName
          ? EmbeddingsModelHelper.getSelectOption(
              `${workspace.embeddingsModelProvider}::${workspace.embeddingsModelDimensions || 0}::${workspace.embeddingsModelName}`
            )
          : null;
      console.log("[WorkspaceDuplication] Embeddings model:", embeddingsModel);

    // Create cross-encoder model SelectOption
    // Handle cases where cross-encoder is not set (null, undefined, empty string, or "__none__")
    let crossEncoderModel: SelectProps.Option | null;
    if (
      workspace.crossEncoderModelProvider &&
      workspace.crossEncoderModelName &&
      workspace.crossEncoderModelProvider !== "__none__" &&
      workspace.crossEncoderModelName !== "__none__"
    ) {
      crossEncoderModel = OptionsHelper.getSelectOption(
        `${workspace.crossEncoderModelProvider}::${workspace.crossEncoderModelName}`
      );
    } else {
      // Explicitly set to "None" option
      crossEncoderModel = OptionsHelper.getSelectOption("__none__");
    }
    console.log("[WorkspaceDuplication] Cross-encoder model:", crossEncoderModel);

    // Transform languages array to SelectProps.Option[]
    // Use languageList to get proper labels, otherwise fallback to value
    const languages: readonly SelectProps.Option[] =
      workspace.languages
        ?.filter((l) => l)
        .map((langValue) => {
          if (languageList) {
            // Find the language in the list to get the proper label
            const langOption = languageList.find((l) => l.value === langValue);
            if (langOption) {
              return { label: langOption.label, value: langOption.value };
            }
          }
          // Fallback: use value as label
          return { label: langValue || "", value: langValue || "" };
        }) || [];
    console.log("[WorkspaceDuplication] Languages:", languages);

    // Transform chunking strategy parameters
    console.log("[WorkspaceDuplication] Raw chunking params:", workspace.chunkingStrategyParameters);
    const chunkingStrategyParams = keyValueArrayToObject(
      workspace.chunkingStrategyParameters
    );
    console.log("[WorkspaceDuplication] Transformed chunking params:", chunkingStrategyParams);

    // Transform parsing strategy parameters
    console.log("[WorkspaceDuplication] Raw parsing params:", workspace.parsingStrategyParameters);
    const parsingStrategyParams = keyValueArrayToObject(
      workspace.parsingStrategyParameters
    );
    console.log("[WorkspaceDuplication] Transformed parsing params:", parsingStrategyParams);

    // Determine the actual strategy to use (with fallback)
    const finalChunkingStrategy = workspace.chunkingStrategy || "recursive";
    const finalParsingStrategy = workspace.parsingStrategy || "default";
    console.log("[WorkspaceDuplication] Final chunking strategy:", finalChunkingStrategy);
    console.log("[WorkspaceDuplication] Final parsing strategy:", finalParsingStrategy);

    // Build allChunkingStrategyParameters (initialize with current strategy)
    // Always include at least the selected strategy to avoid undefined _map errors
    const allChunkingStrategyParameters: Record<string, Record<string, any>> =
      {
        [finalChunkingStrategy]: chunkingStrategyParams,
      };
    console.log("[WorkspaceDuplication] All chunking strategy parameters:", allChunkingStrategyParameters);

    // Build allParsingStrategyParameters
    // Always include at least the selected strategy to avoid undefined _map errors
    const allParsingStrategyParameters: Record<string, Record<string, any>> =
      {
        [finalParsingStrategy]: parsingStrategyParams,
      };
    console.log("[WorkspaceDuplication] All parsing strategy parameters:", allParsingStrategyParameters);

    // Transform vector search parameters (stored in aossEngine field)
    const vectorSearchParameters: Record<string, any> = {
      aoss_engine: workspace.aossEngine
        ? {
            label: workspace.aossEngine.toUpperCase(),
            value: workspace.aossEngine,
          }
        : { label: "FAISS", value: "faiss" },
      // Default values for other vector search parameters
      similarity_metric: { label: "L2", value: "l2" },
      m_value: 16,
      ef_construction: 100,
      ef_search: 100,
    };
    console.log("[WorkspaceDuplication] Vector search parameters:", vectorSearchParameters);

    const duplicatedName = this.appendCopySuffix(workspace.name, locale);
    console.log("[WorkspaceDuplication] Original name:", workspace.name);
    console.log("[WorkspaceDuplication] Duplicated name:", duplicatedName);

    const result = {
      name: duplicatedName,
      selectedChunkingStrategy: finalChunkingStrategy,
      allChunkingStrategyParameters,
      selectedParsingStrategy: finalParsingStrategy,
      allParsingStrategyParameters,
      embeddingsModel,
      languages,
      crossEncoderModel,
      vectorSearchParameters,
      advancedRag: workspace.advancedRag || false,
      hybridSearch: workspace.hybridSearch || false,
      useCustomLoaders: workspace.useCustomLoaders || false,
      extractMetadata: workspace.extractMetadata || false,
    };

    console.log("[WorkspaceDuplication] Final result:", result);
    return result;
    } catch (error) {
      console.error("[WorkspaceDuplication] Error during transformation:", error);
      console.error("[WorkspaceDuplication] Stack trace:", error instanceof Error ? error.stack : "No stack trace");
      throw error;
    }
  }
}
