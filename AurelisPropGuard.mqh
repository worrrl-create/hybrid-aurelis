//+------------------------------------------------------------------+
//|                                            AurelisPropGuard.mqh  |
//|      Protection Prop Firm partagée (HWM $750, Jour $140, News)   |
//|      Serveur aligné GMT+1 (Europe/Paris)                         |
//+------------------------------------------------------------------+
#ifndef AURELIS_PROP_GUARD_MQH
#define AURELIS_PROP_GUARD_MQH

#property strict

class CAurelisPropGuard
{
private:
   double   m_hwm;
   double   m_day_start_equity;
   int      m_last_day_of_year;
   double   m_max_hwm_dd_usd;
   double   m_daily_loss_cap_usd;
   double   m_risk_per_trade_usd;
   int      m_news_before_min;
   int      m_news_after_min;
   bool     m_killed;

public:
   void Init(double max_hwm_dd, double daily_cap, double risk_usd, int news_before_min, int news_after_min)
   {
      m_max_hwm_dd_usd     = max_hwm_dd;
      m_daily_loss_cap_usd = daily_cap;
      m_risk_per_trade_usd = risk_usd;
      m_news_before_min    = news_before_min;
      m_news_after_min     = news_after_min;
      m_killed             = false;

      double eq = AccountInfoDouble(ACCOUNT_EQUITY);
      m_hwm = eq;
      m_day_start_equity = eq;
      MqlDateTime dt;
      TimeToStruct(TimeCurrent(), dt);
      m_last_day_of_year = dt.day_of_year;
   }

   void UpdateEquityState()
   {
      double eq = AccountInfoDouble(ACCOUNT_EQUITY);
      if(eq > m_hwm) m_hwm = eq;

      MqlDateTime dt;
      TimeToStruct(TimeCurrent(), dt);
      if(dt.day_of_year != m_last_day_of_year)
      {
         m_last_day_of_year = dt.day_of_year;
         m_day_start_equity = eq;
         m_killed = false;
      }
   }

   bool IsRiskBreached()
   {
      UpdateEquityState();
      double eq = AccountInfoDouble(ACCOUNT_EQUITY);
      double hwm_dd = m_hwm - eq;
      double daily_loss = m_day_start_equity - eq;
      if(hwm_dd >= m_max_hwm_dd_usd || daily_loss >= m_daily_loss_cap_usd)
      {
         m_killed = true;
         return true;
      }
      return m_killed;
   }

   bool IsInSessionGMT1(int start_hour, int start_min, int end_hour, int end_min)
   {
      MqlDateTime dt;
      TimeToStruct(TimeCurrent(), dt); // Serveur aligné GMT+1 Paris
      int now_m   = dt.hour * 60 + dt.min;
      int start_m = start_hour * 60 + start_min;
      int end_m   = end_hour * 60 + end_min;
      if(start_m <= end_m)
         return (now_m >= start_m && now_m <= end_m);
      return (now_m >= start_m || now_m <= end_m);
   }

   bool IsUSDHighImpactNewsWindow()
   {
      MqlCalendarValue values[];
      datetime t_from = TimeCurrent() - m_news_after_min * 60;
      datetime t_to   = TimeCurrent() + m_news_before_min * 60;
      if(CalendarValueHistory(values, t_from, t_to, "US") <= 0)
         return false;

      for(int i = 0; i < ArraySize(values); i++)
      {
         MqlCalendarEvent ev;
         if(CalendarEventById(values[i].event_id, ev))
         {
            if(ev.importance == CALENDAR_IMPORTANCE_HIGH)
               return true;
         }
      }
      return false;
   }

   double CalculateLotForRisk(string symbol, double sl_distance_price)
   {
      if(sl_distance_price <= 0.0) return 0.0;
      double tick_size  = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
      double tick_value = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
      double vol_step   = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
      double vol_min    = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
      double vol_max    = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
      if(tick_size <= 0.0 || tick_value <= 0.0 || vol_step <= 0.0) return 0.0;

      double loss_per_lot = (sl_distance_price / tick_size) * tick_value;
      if(loss_per_lot <= 0.0) return 0.0;

      double raw_lot = m_risk_per_trade_usd / loss_per_lot;
      double lot = MathFloor(raw_lot / vol_step) * vol_step;
      lot = MathMax(vol_min, MathMin(vol_max, lot));
      return NormalizeDouble(lot, 2);
   }

   double CalculateSessionVWAP(string symbol, ENUM_TIMEFRAMES tf, int max_bars = 96)
   {
      MqlRates rates[];
      ArraySetAsSeries(rates, true);
      int copied = CopyRates(symbol, tf, 1, max_bars, rates);
      if(copied <= 0) return 0.0;

      MqlDateTime d_today;
      TimeToStruct(rates[0].time, d_today);
      double pv = 0.0;
      double vol_sum = 0.0;
      for(int i = 0; i < copied; i++)
      {
         MqlDateTime d;
         TimeToStruct(rates[i].time, d);
         if(d.day_of_year != d_today.day_of_year) break;
         double tp = (rates[i].high + rates[i].low + rates[i].close) / 3.0;
         double v  = (double)rates[i].tick_volume;
         pv += tp * v;
         vol_sum += v;
      }
      return (vol_sum > 0.0) ? (pv / vol_sum) : 0.0;
   }
};

#endif
