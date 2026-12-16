import { ApolloClient, HttpLink, InMemoryCache } from "@apollo/client";

const uri = import.meta.env.VITE_GRAPHQL_URL ?? "http://localhost:8000/graphql";

export const apiClient = new ApolloClient({
	link: new HttpLink({ uri }),
	cache: new InMemoryCache(),
});
