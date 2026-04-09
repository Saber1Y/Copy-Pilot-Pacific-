export type RiskMode = "safe" | "balanced" | "aggressive";

export type Trader = {
  id: number;
  address: string;
  name: string;
  total_trades: number;
  win_rate: number;
  total_pnl: number;
  max_drawdown: number;
  avg_leverage: number;
  score: number;
  risk_level: string;
  trading_style: string;
  last_active: string | null;
  created_at: string | null;
  followers_count?: number;
};

export type UserPosition = {
  id: number;
  symbol: string;
  side: string;
  size: number;
  entry_price: number;
  current_price: number;
  leverage: number;
  pnl: number;
  pnl_pct: number;
  stop_loss: number | null;
  take_profit: number | null;
  copied_from_trader_id: number | null;
  original_size: number | null;
  original_leverage: number | null;
  opened_at: string | null;
  closed_at: string | null;
  status: string;
};

export type UserProfile = {
  id: number;
  address: string;
  equity: number;
  risk_mode: RiskMode;
  max_leverage: number;
  max_position_pct: number;
  max_daily_loss_pct: number;
  auto_tp_sl: boolean;
  created_at: string | null;
  positions?: UserPosition[];
  following_count?: number;
};

export type FollowingTrader = {
  trader_id: number;
  trader_name: string;
  trader_address: string;
  allocation_pct: number;
  max_leverage: number;
  max_position_pct: number;
  risk_mode: RiskMode;
  score: number;
  is_active: boolean;
};

export type ActivityEvent = {
  id: number;
  type: string;
  message: string;
  metadata: string | null;
  created_at: string | null;
};

export type SimulationResult = {
  size: number;
  leverage: number;
  risk_mode: RiskMode;
  allocation_pct: number;
  max_position_pct: number;
  original_size: number;
  original_leverage: number;
  stop_loss: number;
  take_profit: number;
};

export type SimulationResponse = {
  follower_equity: number;
  whale_position_size: number;
  whale_leverage: number;
  allocation_pct: number;
  risk_mode: RiskMode;
  result: SimulationResult;
};

export type CreateUserPayload = {
  address: string;
  equity: number;
  risk_mode: RiskMode;
};

export type UpdateUserSettingsPayload = Partial<{
  risk_mode: RiskMode;
  max_leverage: number;
  max_position_pct: number;
  max_daily_loss_pct: number;
  auto_tp_sl: boolean;
}>;

export type FollowTraderPayload = {
  user_address: string;
  trader_id: number;
  allocation_pct: number;
  max_leverage?: number;
  max_position_pct?: number;
  risk_mode?: RiskMode;
};

export type UnfollowTraderPayload = {
  user_address: string;
  trader_id: number;
};

export type DemoSeedPayload = {
  user_address: string;
  create_user: boolean;
};

export type DemoSeedResponse = {
  message: string;
  traders: Trader[];
  user: UserProfile | null;
};

export type DemoBootstrapPayload = {
  user_address: string;
  create_user: boolean;
  trader_id?: number;
  allocation_pct?: number;
  max_leverage?: number;
  max_position_pct?: number;
  risk_mode?: RiskMode;
  create_trade?: boolean;
};

export type DemoBootstrapResponse = {
  message: string;
  traders: Trader[];
  user: UserProfile;
  selected_trader: Trader;
  following: FollowingTrader[];
  positions: UserPosition[];
  events: ActivityEvent[];
  trade_result: {
    trader_id: number;
    results: Array<{
      user_id: number;
      status: string;
      reasons?: string[];
      error?: string;
    }>;
  } | null;
};

export type DemoTradePayload = {
  trader_id: number;
  symbol: string;
  side: "long" | "short";
  size: number;
  leverage: number;
  entry_price: number;
  trader_equity: number;
};

export type DemoTradeResponse = {
  message: string;
  trade: DemoTradePayload;
  result: {
    trader_id: number;
    results: Array<{
      user_id: number;
      status: string;
      reasons?: string[];
      error?: string;
    }>;
  };
};

export type DemoPricePayload = {
  user_address: string;
  symbol?: string;
  current_price: number;
};

export type DemoPriceResponse = {
  message: string;
  updates: Array<{
    position_id: number;
    current_price: number;
    pnl: number;
    pnl_pct: number;
    actions_taken: string[];
  }>;
  positions: UserPosition[];
  events: ActivityEvent[];
};
