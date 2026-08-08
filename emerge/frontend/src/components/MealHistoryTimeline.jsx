import React, { useEffect, useState } from "react";
import axios from "axios";
import { API } from "@/App";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Utensils, Calendar } from "lucide-react";

const MealHistoryTimeline = ({ patientId, refreshKey }) => {
  const [history, setHistory] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!patientId) return;
    setLoading(true);
    axios.get(`${API}/patients/${patientId}/meal-history?days=7`)
      .then(r => setHistory(r.data))
      .catch(e => console.error(e))
      .finally(() => setLoading(false));
  }, [patientId, refreshKey]);

  const formatDay = (dateStr) => {
    const today = new Date().toISOString().slice(0, 10);
    const yest = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
    if (dateStr === today) return "Today";
    if (dateStr === yest) return "Yesterday";
    const d = new Date(dateStr);
    return d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
  };

  return (
    <Card className="border-border" data-testid="meal-history-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Calendar className="w-5 h-5" />
          7-Day Meal Timeline
        </CardTitle>
      </CardHeader>
      <CardContent>
        {loading ? (
          <p className="text-sm text-muted-foreground">Loading...</p>
        ) : !history || history.timeline.length === 0 ? (
          <p className="text-sm text-muted-foreground">No meals tracked yet</p>
        ) : (
          <div className="space-y-4">
            {history.timeline.slice().reverse().map((day) => (
              <div key={day.date} className="border-l-2 border-border pl-4 relative">
                <div className="absolute -left-1.5 top-1 w-3 h-3 rounded-full bg-primary" />
                <div className="flex items-baseline justify-between">
                  <p className="font-medium text-foreground text-sm">{formatDay(day.date)}</p>
                  <span className="text-xs text-muted-foreground">
                    {day.meals_count} meals · {Math.round(day.totals.calories)} kcal
                  </span>
                </div>
                {day.meals.length === 0 ? (
                  <p className="text-xs text-muted-foreground italic mt-1">No meals logged</p>
                ) : (
                  <div className="mt-2 space-y-1">
                    {day.meals.slice(0, 4).map((m, i) => (
                      <div key={i} className="flex items-center gap-2 text-xs" data-testid={`history-meal-${day.date}-${i}`}>
                        <Utensils className="w-3 h-3 text-muted-foreground" />
                        <span className="text-foreground">{m.food_name}</span>
                        <Badge variant="outline" className="text-xs">{m.meal_type}</Badge>
                        <span className="text-muted-foreground ml-auto">{Math.round(m.calories)} kcal</span>
                      </div>
                    ))}
                    {day.meals.length > 4 && (
                      <p className="text-xs text-muted-foreground italic">+{day.meals.length - 4} more</p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
};

export default MealHistoryTimeline;
