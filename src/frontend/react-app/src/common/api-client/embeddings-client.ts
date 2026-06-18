import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import {
  listEmbeddingModels,
  calculateEmbeddings,
} from "../../graphql/queries";
import { ListEmbeddingModelsQuery, CalculateEmbeddingsQuery } from "../../API";

const client = generateClient();

export class EmbeddingsClient {
  async getModels(): Promise<
    GraphQLResult<GraphQLQuery<ListEmbeddingModelsQuery>>
  > {
    const result = await client.graphql<GraphQLQuery<ListEmbeddingModelsQuery>>({
      query: listEmbeddingModels,
    });
    return result;
  }

  async getEmbeddings(
    provider: string,
    model: string,
    input: string[],
    task: "retrieve" | "store"
  ): Promise<GraphQLResult<GraphQLQuery<CalculateEmbeddingsQuery>>> {
    const result = client.graphql<GraphQLQuery<CalculateEmbeddingsQuery>>({
      query: calculateEmbeddings,
      variables: {
        input: {
          provider: provider,
          model: model,
          passages: input,
          task: task,
        },
      },
    });
    return result;
  }
}
