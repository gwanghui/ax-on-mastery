import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listKendraIndexes, isKendraDataSynching } from "../../graphql/queries";
import { startKendraDataSync } from "../../graphql/mutations";
import {
  ListKendraIndexesQuery,
  IsKendraDataSynchingQuery,
  StartKendraDataSyncMutation,
} from "../../API";

const client = generateClient();

export class KendraClient {
  async getKendraIndexes(): Promise<
    GraphQLResult<GraphQLQuery<ListKendraIndexesQuery>>
  > {
    const result = await client.graphql<GraphQLQuery<ListKendraIndexesQuery>>({
      query: listKendraIndexes,
    });
    return result;
  }

  async startKendraDataSync(
    workspaceId: string
  ): Promise<GraphQLResult<GraphQLQuery<StartKendraDataSyncMutation>>> {
    const result = await client.graphql<GraphQLQuery<StartKendraDataSyncMutation>>(
      {
        query: startKendraDataSync,
        variables: {
          workspaceId,
        },
      }
    );
    return result;
  }

  async kendraIsSyncing(
    workspaceId: string
  ): Promise<GraphQLResult<GraphQLQuery<IsKendraDataSynchingQuery>>> {
    const result = await client.graphql<GraphQLQuery<IsKendraDataSynchingQuery>>({
      query: isKendraDataSynching,
      variables: {
        workspaceId,
      },
    });
    return result;
  }
}
