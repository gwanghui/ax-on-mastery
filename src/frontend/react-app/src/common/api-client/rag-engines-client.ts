import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listRagEngines } from "../../graphql/queries";
import { ListRagEnginesQuery } from "../../API";

const client = generateClient();

export class RagEnginesClient {
  async getRagEngines(): Promise<
    GraphQLResult<GraphQLQuery<ListRagEnginesQuery>>
  > {
    const result = await client.graphql<GraphQLQuery<ListRagEnginesQuery>>({
      query: listRagEngines,
    });
    return result;
  }
}
