import React, { useEffect, useState } from "react";
import axios from "axios";
import { useParams } from "react-router-dom";
import { API } from "@/App";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { toast } from "sonner";
import { User, Calendar, Activity, Utensils, RefreshCw, Check, Flame, Beef, Wheat, Droplet } from "lucide-react";
import RecommendationExplanation from "@/components/RecommendationExplanation";
import MealHistoryTimeline from "@/components/MealHistoryTimeline";
import WeightTrendCard from "@/components/WeightTrendCard";
import ComplianceCard from "@/components/ComplianceCard";

const PatientDashboard = () => {
  const { patientId } = useParams();
  const [dashboard, setDashboard] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [selectedMealType, setSelectedMealType] = useState("Breakfast");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [dataRefreshKey, setDataRefreshKey] = useState(0);

  useEffect(() => {
    fetchDashboard();
    fetchRecommendations("Breakfast");
  }, [patientId]);

  const fetchDashboard = async () => {
    try {
      const response = await axios.get(`${API}/patients/${patientId}/dashboard`);
      setDashboard(response.data);
      setLoading(false);
    } catch (error) {
      console.error("Failed to fetch dashboard:", error);
      toast.error("Failed to load dashboard");
      setLoading(false);
    }
  };

  const fetchRecommendations = async (mealType, excludeFoods = []) => {
    try {
      setRefreshing(true);
      const response = await axios.post(`${API}/recommendations`, {
        patient_id: patientId,
        meal_type: mealType,
        exclude_foods: excludeFoods
      });
      setRecommendations(response.data.recommendations);
      setRefreshing(false);
    } catch (error) {
      console.error("Failed to fetch recommendations:", error);
      toast.error("Failed to load recommendations");
      setRefreshing(false);
    }
  };

  const handleRefresh = async () => {
    const excludedFoods = recommendations.map(r => r.food_name);
    await fetchRecommendations(selectedMealType, excludedFoods);
    toast.success("Recommendations refreshed!");
  };

  const handleAcceptMeal = async (meal) => {
    try {
      await axios.post(`${API}/meals/track`, {
        patient_id: patientId,
        meal_type: selectedMealType,
        food_name: meal.food_name,
        calories: meal.calories,
        protein_g: meal.protein_g,
        fiber_g: meal.fiber_g,
        fat_g: meal.fat_g,
        carbs_g: meal.carbs_g,
        consumed_at: new Date().toISOString()
      });
      
      toast.success(`${meal.food_name} tracked successfully!`);
      fetchDashboard();
      fetchRecommendations(selectedMealType);
      setDataRefreshKey(k => k + 1);
    } catch (error) {
      console.error("Failed to track meal:", error);
      toast.error("Failed to track meal");
    }
  };

  const calculateProgress = (consumed, target) => {
    return Math.min((consumed / target) * 100, 100);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto mb-4"></div>
          <p className="text-muted-foreground">Loading your dashboard...</p>
        </div>
      </div>
    );
  }

  const { patient, nutrition_profile, today } = dashboard || {};

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <div className="border-b border-border bg-surface">
        <div className="max-w-7xl mx-auto px-6 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className="w-14 h-14 rounded-full bg-primary/10 flex items-center justify-center">
                <User className="w-7 h-7 text-primary" />
              </div>
              <div>
                <h1 className="text-3xl font-bold text-foreground tracking-tight">{patient?.name}</h1>
                <p className="text-sm text-muted-foreground flex items-center gap-2 mt-1">
                  <Calendar className="w-4 h-4" />
                  {new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
                </p>
              </div>
            </div>
            <Badge className="bg-primary text-primary-foreground px-4 py-2 text-sm font-semibold" data-testid="patient-bmi-badge">
              BMI: {patient?.bmi}
            </Badge>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-8">
        {/* Today's Progress Grid */}
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4 mb-8">
          <Card className="border-border" data-testid="calories-progress-card">
            <CardContent className="p-6">
              <div className="flex items-center justify-between mb-3">
                <div className="p-2 bg-primary/10 rounded-lg">
                  <Flame className="w-5 h-5 text-primary" />
                </div>
                <span className="text-xs font-medium text-muted-foreground">CALORIES</span>
              </div>
              <div className="space-y-2">
                <div className="flex items-baseline gap-2">
                  <span className="text-2xl font-bold text-foreground">{today?.consumed?.calories || 0}</span>
                  <span className="text-sm text-muted-foreground">/ {nutrition_profile?.daily_calories}</span>
                </div>
                <Progress value={calculateProgress(today?.consumed?.calories || 0, nutrition_profile?.daily_calories)} className="h-2" />
              </div>
            </CardContent>
          </Card>

          <Card className="border-border" data-testid="protein-progress-card">
            <CardContent className="p-6">
              <div className="flex items-center justify-between mb-3">
                <div className="p-2 bg-secondary/10 rounded-lg">
                  <Beef className="w-5 h-5 text-secondary" />
                </div>
                <span className="text-xs font-medium text-muted-foreground">PROTEIN</span>
              </div>
              <div className="space-y-2">
                <div className="flex items-baseline gap-2">
                  <span className="text-2xl font-bold text-foreground">{today?.consumed?.protein_g || 0}g</span>
                  <span className="text-sm text-muted-foreground">/ {nutrition_profile?.protein_g}g</span>
                </div>
                <Progress value={calculateProgress(today?.consumed?.protein_g || 0, nutrition_profile?.protein_g)} className="h-2" />
              </div>
            </CardContent>
          </Card>

          <Card className="border-border" data-testid="fiber-progress-card">
            <CardContent className="p-6">
              <div className="flex items-center justify-between mb-3">
                <div className="p-2 bg-warning/10 rounded-lg">
                  <Wheat className="w-5 h-5 text-warning" />
                </div>
                <span className="text-xs font-medium text-muted-foreground">FIBER</span>
              </div>
              <div className="space-y-2">
                <div className="flex items-baseline gap-2">
                  <span className="text-2xl font-bold text-foreground">{today?.consumed?.fiber_g || 0}g</span>
                  <span className="text-sm text-muted-foreground">/ {nutrition_profile?.fiber_g}g</span>
                </div>
                <Progress value={calculateProgress(today?.consumed?.fiber_g || 0, nutrition_profile?.fiber_g)} className="h-2" />
              </div>
            </CardContent>
          </Card>

          <Card className="border-border" data-testid="meals-completed-card">
            <CardContent className="p-6">
              <div className="flex items-center justify-between mb-3">
                <div className="p-2 bg-success/10 rounded-lg">
                  <Utensils className="w-5 h-5 text-success" />
                </div>
                <span className="text-xs font-medium text-muted-foreground">MEALS</span>
              </div>
              <div className="space-y-2">
                <div className="flex items-baseline gap-2">
                  <span className="text-2xl font-bold text-foreground">{today?.meals_completed || 0}</span>
                  <span className="text-sm text-muted-foreground">/ 3 today</span>
                </div>
                <Progress value={(today?.meals_completed || 0) * 33.33} className="h-2" />
              </div>
            </CardContent>
          </Card>

          <ComplianceCard patientId={patientId} refreshKey={dataRefreshKey} />
        </div>

        {/* Meal Recommendations */}
        <Card className="border-border" data-testid="recommendations-card">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-2xl">Meal Recommendations</CardTitle>
                <CardDescription>Personalized for your nutrition profile</CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={handleRefresh}
                disabled={refreshing}
                data-testid="refresh-recommendations-button"
              >
                <RefreshCw className={`w-4 h-4 mr-2 ${refreshing ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            <div className="flex gap-2 mb-6">
              {["Breakfast", "Lunch", "Dinner"].map((mealType) => (
                <Button
                  key={mealType}
                  variant={selectedMealType === mealType ? "default" : "outline"}
                  size="sm"
                  onClick={() => {
                    setSelectedMealType(mealType);
                    fetchRecommendations(mealType);
                  }}
                  data-testid={`meal-type-${mealType.toLowerCase()}-button`}
                >
                  {mealType}
                </Button>
              ))}
            </div>

            <div className="space-y-4">
              {recommendations.map((meal, idx) => (
                <Card key={idx} className="meal-card border-border" data-testid={`meal-recommendation-${idx}`}>
                  <CardContent className="p-6">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-3 mb-2">
                          <h3 className="text-lg font-semibold text-foreground">{meal.food_name}</h3>
                          {meal.cuisine && (
                            <Badge variant="outline" className="text-xs">{meal.cuisine}</Badge>
                          )}
                        </div>
                        
                        <div className="flex flex-wrap gap-2 mb-3">
                          {meal.clinical_match?.map((reason, i) => (
                            <Badge key={i} variant="secondary" className="bg-success/10 text-success border-0">
                              {reason}
                            </Badge>
                          ))}
                          {meal.warnings?.map((warn, i) => (
                            <Badge key={`w-${i}`} variant="secondary" className="bg-warning/10 text-warning border-0">
                              ⚠ {warn}
                            </Badge>
                          ))}
                        </div>

                        {meal.ingredients && meal.ingredients.length > 0 && (
                          <p className="text-xs text-muted-foreground mb-3">
                            <span className="font-medium">Ingredients:</span> {meal.ingredients.slice(0, 6).join(", ")}
                          </p>
                        )}

                        <div className="grid grid-cols-5 gap-4 text-sm">
                          <div>
                            <p className="text-muted-foreground">Calories</p>
                            <p className="font-semibold text-foreground">{meal.calories}</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">Protein</p>
                            <p className="font-semibold text-foreground">{meal.protein_g}g</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">Fiber</p>
                            <p className="font-semibold text-foreground">{meal.fiber_g}g</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">Fat</p>
                            <p className="font-semibold text-foreground">{meal.fat_g}g</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">Carbs</p>
                            <p className="font-semibold text-foreground">{meal.carbs_g}g</p>
                          </div>
                        </div>

                        <RecommendationExplanation explanations={meal.explanations} />
                      </div>

                      <div className="ml-4 flex flex-col items-end gap-2">
                        <Badge className="bg-primary/10 text-primary border-0 font-bold">
                          Score: {meal.score}
                        </Badge>
                        <Button
                          size="sm"
                          onClick={() => handleAcceptMeal(meal)}
                          data-testid={`accept-meal-${idx}-button`}
                        >
                          <Check className="w-4 h-4 mr-1" />
                          Accept
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
              {recommendations.length === 0 && (
                <p className="text-center text-muted-foreground py-8">No recommendations available. Try refreshing.</p>
              )}
            </div>
          </CardContent>
        </Card>

        {/* History + Weight grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
          <MealHistoryTimeline patientId={patientId} refreshKey={dataRefreshKey} />
          <WeightTrendCard patientId={patientId} onWeightLogged={() => { setDataRefreshKey(k => k + 1); fetchDashboard(); }} />
        </div>
      </div>
    </div>
  );
};

export default PatientDashboard;
