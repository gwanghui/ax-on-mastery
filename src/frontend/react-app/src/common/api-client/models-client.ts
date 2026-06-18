import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listModels } from "../../graphql/queries";
import { ListModelsQuery } from "../../API";

const client = generateClient();

export class ModelsClient {
  async getModels(): Promise<GraphQLResult<GraphQLQuery<ListModelsQuery>>> {
    const result = await client.graphql<GraphQLQuery<ListModelsQuery>>({
      query: listModels,
    });

    return result;
  }
}
