import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listRoles } from "../../graphql/queries";
import { ListRolesQuery } from "../../API";

const client = generateClient();

export class RolesClient {
  async getRoles(): Promise<GraphQLResult<GraphQLQuery<ListRolesQuery>>> {
    const result = await client.graphql<GraphQLQuery<ListRolesQuery>>({
      query: listRoles,
    });

    return result;
  }
}
