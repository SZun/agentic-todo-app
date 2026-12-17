import { ApolloClient, HttpLink, InMemoryCache } from "@apollo/client";
import { getToken } from "../auth";
import { handleUnauthorized } from "../auth.svelte";

const uri = import.meta.env.VITE_GRAPHQL_URL ?? "http://localhost:8000/graphql";

export const apiClient = new ApolloClient({
	link: new HttpLink({
		// uri MUST be passed explicitly: HttpLink's default is the relative
		// "/graphql", which resolves against the page origin (GitHub Pages
		// answers 405) instead of the baked backend URL.
		uri,
		// Custom fetch: inject the Bearer header per-request (the token can
		// change between requests via login/logout/401) and flip the reactive
		// auth state on any 401 so the app shows the login screen again.
		fetch: async (input, init) => {
			const token = getToken();
			const headers = new Headers(init?.headers);
			if (token) headers.set("Authorization", `Bearer ${token}`);
			const response = await fetch(input, { ...init, headers });
			if (response.status === 401) handleUnauthorized();
			return response;
		},
	}),
	cache: new InMemoryCache(),
});
