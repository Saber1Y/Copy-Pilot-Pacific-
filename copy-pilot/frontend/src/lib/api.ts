import type {
  ActivityEvent,
  CreateUserPayload,
  DemoBootstrapPayload,
  DemoBootstrapResponse,
  DemoPricePayload,
  DemoPriceResponse,
  DemoSeedPayload,
  DemoSeedResponse,
  DemoTradePayload,
  DemoTradeResponse,
  FollowTraderPayload,
  FollowingTrader,
  SimulationResponse,
  Trader,
  UnfollowTraderPayload,
  UpdateUserSettingsPayload,
  UserPosition,
  UserProfile,
} from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ??
  "http://localhost:8000";

type JsonBody = Record<string, boolean | number | string | undefined>;

async function request<T>(
  path: string,
  init?: RequestInit & { json?: JsonBody },
): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");

  let body = init?.body;

  if (init?.json) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    body,
  });

  if (!response.ok) {
    const fallback = "Request failed";

    try {
      const data = (await response.json()) as { detail?: string };
      throw new Error(data.detail ?? fallback);
    } catch {
      throw new Error(fallback);
    }
  }

  return (await response.json()) as T;
}

export async function getTraders(): Promise<Trader[]> {
  const data = await request<{ traders: Trader[] }>("/api/v1/traders", {
    cache: "no-store",
  });

  return data.traders;
}

export async function scoreTrader(traderId: number) {
  return request<{ scores: Record<string, number | string>; trader: Trader }>(
    `/api/v1/traders/${traderId}/score`,
    { method: "POST" },
  );
}

export async function createUser(payload: CreateUserPayload) {
  return request<{ user: UserProfile; message: string }>("/api/v1/users", {
    method: "POST",
    json: payload,
  });
}

export async function getUser(address: string) {
  return request<UserProfile>(`/api/v1/users/${address}`, {
    cache: "no-store",
  });
}

export async function updateUserSettings(
  address: string,
  payload: UpdateUserSettingsPayload,
) {
  return request<{ user: UserProfile; message: string }>(
    `/api/v1/users/${address}/settings`,
    {
      method: "PUT",
      json: payload,
    },
  );
}

export async function followTrader(payload: FollowTraderPayload) {
  return request<{ message: string; following: FollowingTrader }>(
    "/api/v1/follow",
    {
      method: "POST",
      json: payload,
    },
  );
}

export async function unfollowTrader(payload: UnfollowTraderPayload) {
  return request<{ message: string }>("/api/v1/follow", {
    method: "DELETE",
    json: payload,
  });
}

export async function getFollowing(address: string) {
  const data = await request<{ following: FollowingTrader[] }>(
    `/api/v1/follow/${address}`,
    {
      cache: "no-store",
    },
  );

  return data.following;
}

export async function getPositions(address: string) {
  const data = await request<{ positions: UserPosition[] }>(
    `/api/v1/positions/${address}`,
    {
      cache: "no-store",
    },
  );

  return data.positions;
}

export async function getEvents(address: string) {
  const data = await request<{ events: ActivityEvent[] }>(
    `/api/v1/events/${address}`,
    {
      cache: "no-store",
    },
  );

  return data.events;
}

export async function simulateCopy(params: {
  follower_equity: number;
  whale_position_size: number;
  whale_leverage: number;
  whale_equity?: number;
  allocation_pct?: number;
  risk_mode: string;
}) {
  const searchParams = new URLSearchParams(
    Object.entries(params).map(([key, value]) => [key, String(value)]),
  );

  return request<SimulationResponse>(
    `/api/v1/simulate?${searchParams.toString()}`,
    {
      cache: "no-store",
    },
  );
}

export async function seedDemoEnvironment(payload: DemoSeedPayload) {
  return request<DemoSeedResponse>("/api/v1/demo/seed", {
    method: "POST",
    json: payload,
  });
}

export async function bootstrapDemoEnvironment(payload: DemoBootstrapPayload) {
  return request<DemoBootstrapResponse>("/api/v1/demo/bootstrap", {
    method: "POST",
    json: payload,
  });
}

export async function triggerDemoTrade(payload: DemoTradePayload) {
  return request<DemoTradeResponse>("/api/v1/demo/trade", {
    method: "POST",
    json: payload,
  });
}

export async function updateDemoPrice(payload: DemoPricePayload) {
  return request<DemoPriceResponse>("/api/v1/demo/price", {
    method: "POST",
    json: payload,
  });
}

export { API_BASE_URL };
