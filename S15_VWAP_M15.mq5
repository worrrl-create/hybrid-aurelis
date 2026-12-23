//+------------------------------------------------------------------+
//|                                                 S15_VWAP_M15.mq5 |
//|     Magic 15001 | $30/trade | VWAP + EMA 100 + ATR 14 (GMT+1)    |
//+------------------------------------------------------------------+
#property copyright "HYBRID AURELIS Suite"
#property version   "1.42"
#property strict

#include <Trade/Trade.mqh>
#include "../Include/AurelisPropGuard.mqh"

input long   InpMagic            = 15001;
input double InpRiskUSD          = 30.0;
input double InpMaxHWMDrawdown   = 750.0;
input double InpDailyLossCap     = 140.0;
input int    InpEMA100Period     = 100;
input int    InpATRPeriod        = 14;
input double InpSL_ATR_Mult      = 1.5;
input double InpTP_RR            = 1.65;
input int    InpStartHourGMT1    = 1;
input int    InpStartMinGMT1     = 30;
input int    InpEndHourGMT1      = 14;
input int    InpEndMinGMT1       = 0;
input int    InpNewsPauseMin     = 30;

CTrade            g_trade;
CAurelisPropGuard g_guard;
int               g_ema_handle = INVALID_HANDLE;
int               g_atr_handle = INVALID_HANDLE;
datetime          g_last_bar   = 0;

int OnInit()
{
   g_trade.SetExpertMagicNumber(InpMagic);
   g_guard.Init(InpMaxHWMDrawdown, InpDailyLossCap, InpRiskUSD, InpNewsPauseMin, InpNewsPauseMin);
   g_ema_handle = iMA(_Symbol, PERIOD_M15, InpEMA100Period, 0, MODE_EMA, PRICE_CLOSE);
   g_atr_handle = iATR(_Symbol, PERIOD_M15, InpATRPeriod);
   if(g_ema_handle == INVALID_HANDLE || g_atr_handle == INVALID_HANDLE)
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_ema_handle != INVALID_HANDLE) IndicatorRelease(g_ema_handle);
   if(g_atr_handle != INVALID_HANDLE) IndicatorRelease(g_atr_handle);
}

bool HasOpenMagic()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(PositionGetTicket(i) > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
         return true;
   }
   return false;
}

void OnTick()
{
   if(g_guard.IsRiskBreached()) return;
   if(!g_guard.IsInSessionGMT1(InpStartHourGMT1, InpStartMinGMT1, InpEndHourGMT1, InpEndMinGMT1)) return;
   if(g_guard.IsUSDHighImpactNewsWindow()) return;

   datetime bar_time = iTime(_Symbol, PERIOD_M15, 0);
   if(bar_time == g_last_bar) return;
   g_last_bar = bar_time;

   if(HasOpenMagic()) return;

   double ema[2], atr[2];
   if(CopyBuffer(g_ema_handle, 0, 1, 2, ema) < 2) return;
   if(CopyBuffer(g_atr_handle, 0, 1, 2, atr) < 2) return;

   double vwap  = g_guard.CalculateSessionVWAP(_Symbol, PERIOD_M15, 96);
   double close = iClose(_Symbol, PERIOD_M15, 1);
   double prev  = iClose(_Symbol, PERIOD_M15, 2);
   if(vwap <= 0.0 || atr[0] <= 0.0) return;

   double sl_dist = atr[0] * InpSL_ATR_Mult;
   double lot = g_guard.CalculateLotForRisk(_Symbol, sl_dist);
   if(lot <= 0.0) return;

   if(prev <= vwap && close > vwap && close > ema[0])
   {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      g_trade.Buy(lot, _Symbol, ask, NormalizeDouble(ask - sl_dist, _Digits), NormalizeDouble(ask + sl_dist * InpTP_RR, _Digits), "S15_VWAP_M15");
   }
   else if(prev >= vwap && close < vwap && close < ema[0])
   {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      g_trade.Sell(lot, _Symbol, bid, NormalizeDouble(bid + sl_dist, _Digits), NormalizeDouble(bid - sl_dist * InpTP_RR, _Digits), "S15_VWAP_M15");
   }
}
