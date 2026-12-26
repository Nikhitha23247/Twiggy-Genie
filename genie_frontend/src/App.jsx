
import { useEffect, useState, useRef } from "react";
import "./index.css";
import GenieChat from "./GenieChat";
import LiveCart from "./LiveCart";

const API_BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const API_URL = `${API_BASE}/api/restaurants`;

const FALLBACK_IMAGE =
  "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=800&q=85";

function App() {
  const [restaurants, setRestaurants] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const [genieToken, setGenieToken] = useState("");
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({ name: "", email: "", password: "", address: "", city: "Hyderabad", diet: "veg", allergens: "", default_budget: 500 });
  const [authMessage, setAuthMessage] = useState("");
  const [authLoading, setAuthLoading] = useState(false);

  async function submitAuth(event) {
    event.preventDefault();
    setAuthLoading(true);
    setAuthMessage("");
    try {
      const isRegister = authMode === "register";
      const payload = isRegister
        ? { ...authForm, allergens: authForm.allergens.split(",").map((x) => x.trim()).filter(Boolean), default_budget: Number(authForm.default_budget) }
        : { email: authForm.email, password: authForm.password };
      const response = await fetch(`${API_BASE}/api/auth/${isRegister ? "register" : "login"}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Authentication failed.");
      setGenieToken(data.token);
      setAuthMessage(isRegister ? "Account created and signed in." : "Signed in successfully.");
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setAuthLoading(false);
    }
  }
  const [cartRefreshKey, setCartRefreshKey] = useState(0);

  // Restaurant filters
  const [selectedCity, setSelectedCity] = useState("All");
  const [selectedCuisine, setSelectedCuisine] = useState("All");
  const [minRating, setMinRating] = useState("0");
  const [sortBy, setSortBy] = useState("rating");

  // Customer location
  const [customerLocation, setCustomerLocation] = useState(null);
  const [locationLoading, setLocationLoading] = useState(false);
  const [locationMessage, setLocationMessage] = useState("");

  // Food preferences
  const [vegetarianOnly, setVegetarianOnly] = useState(false);
  const [jainFriendlyOnly, setJainFriendlyOnly] = useState(false);
  const [maxPrice, setMaxPrice] = useState("All");
  const [maxSpiceLevel, setMaxSpiceLevel] = useState("All");
  const [excludedAllergens, setExcludedAllergens] = useState([]);

  // Selected restaurant and menu
  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);
  const [menuLoading, setMenuLoading] = useState(false);
  const [menuError, setMenuError] = useState("");

  // Recommendations
  const [recommendations, setRecommendations] = useState(null);
  const [recommendationLoading, setRecommendationLoading] = useState(false);
  const [recommendationError, setRecommendationError] = useState("");

  const menuSectionRef = useRef(null);

  // Allergen options
  const allergenOptions = [
    { value: "peanut", label: "Peanuts 🥜" },
    { value: "gluten", label: "Gluten 🌾" },
    { value: "dairy", label: "Dairy 🥛" },
    { value: "tree_nut", label: "Tree Nuts 🌰" },
    { value: "soy", label: "Soy 🫘" },
    { value: "shellfish", label: "Shellfish 🦐" },
  ];

  // Restaurant images
  const cuisineImages = {
    "South Indian":
      "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=900&q=85",
    Biryani:
      "https://images.unsplash.com/photo-1563379091339-03246963d96c?auto=format&fit=crop&w=900&q=85",
    Chinese:
      "https://images.unsplash.com/photo-1563245372-f21724e3856d?auto=format&fit=crop&w=900&q=85",
    "North Indian":
      "https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=900&q=85",
    "Street Food":
      "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=900&q=85",
    Healthy:
      "https://images.unsplash.com/photo-1512621776951-a57141e2eefd?auto=format&fit=crop&w=900&q=85",
    Seafood:
      "https://images.unsplash.com/photo-1519708227418-c8fd9a32b7a2?auto=format&fit=crop&w=900&q=85",
    Desserts:
      "https://images.unsplash.com/photo-1488477181946-6428a0291777?auto=format&fit=crop&w=900&q=85",
  };

  // Build API preference parameters
  const buildPreferenceParams = () => {
    const params = new URLSearchParams();

    if (vegetarianOnly) params.append("vegetarian", "true");
    if (jainFriendlyOnly) params.append("jain_friendly", "true");
    if (maxPrice !== "All") params.append("max_price", maxPrice);
    if (maxSpiceLevel !== "All") {
      params.append("max_spice_level", maxSpiceLevel);
    }
    if (excludedAllergens.length > 0) {
      params.append("exclude_allergens", excludedAllergens.join(","));
    }

    return params;
  };

  // Request customer's current location
  const getCustomerLocation = () => {
    if (!navigator.geolocation) {
      setLocationMessage(
        "Your browser does not support location services."
      );
      return;
    }

    setLocationLoading(true);
    setLocationMessage("Getting your location...");

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setCustomerLocation({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
        });

        setLocationMessage(
          "Location detected successfully! Distance and delivery time are now available."
        );
        setLocationLoading(false);
      },
      (error) => {
        let message = "Unable to get your location.";

        if (error.code === error.PERMISSION_DENIED) {
          message =
            "Location permission denied. Please allow location access in your browser.";
        } else if (error.code === error.POSITION_UNAVAILABLE) {
          message = "Your current location is unavailable.";
        } else if (error.code === error.TIMEOUT) {
          message = "Location request timed out. Please try again.";
        }

        setLocationMessage(message);
        setLocationLoading(false);
      },
      {
        enableHighAccuracy: true,
        timeout: 15000,
        maximumAge: 60000,
      }
    );
  };

  // Image fallback
  const handleImageError = (event) => {
    event.currentTarget.onerror = null;
    event.currentTarget.src = FALLBACK_IMAGE;
  };

  // Handle allergen selection
  const handleAllergenChange = (allergen) => {
    setExcludedAllergens((previous) =>
      previous.includes(allergen)
        ? previous.filter((item) => item !== allergen)
        : [...previous, allergen]
    );
  };

  // Scroll to selected restaurant menu
  useEffect(() => {
    if (selectedRestaurant && menuSectionRef.current) {
      menuSectionRef.current.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [selectedRestaurant]);

  // Fetch restaurants
  useEffect(() => {
    let cancelled = false;

    const fetchRestaurants = async () => {
      setLoading(true);

      try {
        const params = buildPreferenceParams();

        if (customerLocation) {
          params.append("customer_lat", customerLocation.lat);
          params.append("customer_lng", customerLocation.lng);
        }

        const response = await fetch(`${API_URL}?${params.toString()}`);

        if (!response.ok) {
          throw new Error("Failed to load restaurants");
        }

        const data = await response.json();

        if (!cancelled) {
          setRestaurants(
            Array.isArray(data) ? data : data.restaurants || []
          );
        }
      } catch (error) {
        console.error("Error fetching restaurants:", error);

        if (!cancelled) setRestaurants([]);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    fetchRestaurants();

    return () => {
      cancelled = true;
    };
  }, [
    vegetarianOnly,
    jainFriendlyOnly,
    maxPrice,
    maxSpiceLevel,
    excludedAllergens,
    customerLocation,
  ]);

  // Fetch selected restaurant menu
  useEffect(() => {
    if (!selectedRestaurant) {
      setMenu([]);
      return;
    }

    let cancelled = false;

    const fetchMenu = async () => {
      setMenuLoading(true);
      setMenuError("");
      setMenu([]);
      setRecommendations(null);
      setRecommendationError("");

      try {
        const params = buildPreferenceParams();

        const response = await fetch(
          `${API_URL}/${selectedRestaurant.id}/menu?${params.toString()}`
        );

        if (!response.ok) {
          throw new Error("Failed to load menu");
        }

        const data = await response.json();

        if (!cancelled) setMenu(data.menu || []);
      } catch (error) {
        console.error("Error fetching menu:", error);

        if (!cancelled) {
          setMenuError("Unable to load this restaurant's menu.");
        }
      } finally {
        if (!cancelled) setMenuLoading(false);
      }
    };

    fetchMenu();

    return () => {
      cancelled = true;
    };
  }, [
    selectedRestaurant,
    vegetarianOnly,
    jainFriendlyOnly,
    maxPrice,
    maxSpiceLevel,
    excludedAllergens,
  ]);

  // Get personalized recommendations
  const getRecommendations = async () => {
    if (!selectedRestaurant) return;

    setRecommendationLoading(true);
    setRecommendationError("");
    setRecommendations(null);

    try {
      const params = buildPreferenceParams();

      if (Number(minRating) > 0) {
        params.append("min_rating", minRating);
      }

      const response = await fetch(
        `${API_URL}/${selectedRestaurant.id}/recommendations?${params.toString()}`
      );

      if (!response.ok) {
        throw new Error("Failed to get recommendations");
      }

      const data = await response.json();

      setRecommendations({
        ...data,
        recommendations: Array.isArray(data.recommendations)
          ? data.recommendations
          : [],
      });
    } catch (error) {
      console.error("Recommendation error:", error);
      setRecommendationError(
        "Unable to get recommendations. Please try again."
      );
    } finally {
      setRecommendationLoading(false);
    }
  };

  // Search, filter and sort restaurants
  const filteredRestaurants = restaurants
    .filter((restaurant) => {
      const matchesSearch =
        `${restaurant.name} ${restaurant.city} ${restaurant.cuisine}`
          .toLowerCase()
          .includes(search.trim().toLowerCase());

      const matchesCity =
        selectedCity === "All" || restaurant.city === selectedCity;

      const matchesCuisine =
        selectedCuisine === "All" ||
        restaurant.cuisine === selectedCuisine;

      const matchesRating =
        Number(restaurant.rating || 0) >= Number(minRating);

      return (
        matchesSearch &&
        matchesCity &&
        matchesCuisine &&
        matchesRating
      );
    })
    .sort((a, b) => {
      if (sortBy === "rating") {
        return Number(b.rating || 0) - Number(a.rating || 0);
      }

      if (sortBy === "price") {
        const priceA = a.min_dish_price ?? Infinity;
        const priceB = b.min_dish_price ?? Infinity;

        if (priceA !== priceB) return priceA - priceB;
        return Number(b.rating || 0) - Number(a.rating || 0);
      }

      if (sortBy === "distance") {
        const distanceA = a.distance_km ?? Infinity;
        const distanceB = b.distance_km ?? Infinity;

        if (distanceA !== distanceB) return distanceA - distanceB;
        return Number(b.rating || 0) - Number(a.rating || 0);
      }

      if (sortBy === "eta") {
        const etaA = a.estimated_eta_minutes ?? Infinity;
        const etaB = b.estimated_eta_minutes ?? Infinity;

        if (etaA !== etaB) return etaA - etaB;
        return Number(b.rating || 0) - Number(a.rating || 0);
      }

      return 0;
    });

  // Close selected restaurant menu
  const closeMenu = () => {
    setSelectedRestaurant(null);
    setMenu([]);
    setRecommendations(null);
    setMenuError("");
    setRecommendationError("");
  };

  // Open or close restaurant menu
  const toggleMenu = (restaurant) => {
    if (selectedRestaurant?.id === restaurant.id) {
      closeMenu();
      return;
    }

    setMenu([]);
    setMenuError("");
    setRecommendations(null);
    setRecommendationError("");
    setSelectedRestaurant(restaurant);
  };

  // Display restaurant price band
  const getPriceLabel = (priceBand) => {
    const band = Number(priceBand);

    if (band === 1) return "Low";
    if (band === 2) return "Medium";
    if (band === 3) return "High";

    return "Not available";
  };

  // Render restaurant card
  const renderRestaurantCard = (restaurant, selected = false) => {
    return (
      <div className="restaurant-card">
        <img
          className="food-image"
          src={cuisineImages[restaurant.cuisine] || FALLBACK_IMAGE}
          alt={`${restaurant.cuisine} food`}
          loading="lazy"
          onError={handleImageError}
        />

        <div className="card-content">
          <h3>{restaurant.name}</h3>
          <p>📍 {restaurant.city}</p>
          <p>🍴 {restaurant.cuisine}</p>

          {restaurant.distance_km != null && (
            <p>📍 Distance: {restaurant.distance_km} km</p>
          )}

          {restaurant.estimated_eta_minutes != null && (
            <p>
              🛵 Estimated Delivery: {restaurant.estimated_eta_minutes} minutes
            </p>
          )}

          <div className="rating">⭐ {restaurant.rating}</div>

          <p>
            💰 Starting Price:{" "}
            {restaurant.min_dish_price != null
              ? `₹${restaurant.min_dish_price}`
              : "Not available"}
          </p>

          <p>Price Range: {getPriceLabel(restaurant.price_band)}</p>

          {!selected && (
            <button
              className="view-menu-button"
              onClick={() => toggleMenu(restaurant)}
            >
              View Menu & Recommendations
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="app">
      {/* Navigation Bar */}
      <header className="navbar">
        <h2>🍽️ Twiggy Genie</h2>
        <nav><a href="#assistant">Ask Genie</a><a href="#restaurants">Restaurants</a></nav>
      </header>

      {/* Twiggy Genie AI Chat and Live Cart */}
      <section className="genie-access-section" id="assistant">
        <h2>Tell Genie what you’re craving</h2>

        <p>Genie respects your diet and allergies, and asks before placing any order.</p>

        {!genieToken.trim() && (
          <div className="auth-panel" style={{ maxWidth: 620, margin: "0 auto 20px", padding: 18, border: "1px solid #ddd", borderRadius: 12 }}>
            <div style={{ display: "flex", gap: 10, marginBottom: 14 }}>
              <button type="button" aria-pressed={authMode === "login"} onClick={() => setAuthMode("login")}>Log in</button>
              <button type="button" aria-pressed={authMode === "register"} onClick={() => setAuthMode("register")}>Sign up</button>
            </div>
            <form onSubmit={submitAuth} style={{ display: "grid", gap: 10 }}>
              {authMode === "register" && <input required placeholder="Full name" value={authForm.name} onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })} />}
              <input required type="email" placeholder="Email" value={authForm.email} onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} />
              <input required type="password" minLength={8} placeholder="Password (minimum 8 characters)" value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} />
              {authMode === "register" && <>
                <input required placeholder="Delivery address" value={authForm.address} onChange={(e) => setAuthForm({ ...authForm, address: e.target.value })} />
                <input required placeholder="City" value={authForm.city} onChange={(e) => setAuthForm({ ...authForm, city: e.target.value })} />
                <select value={authForm.diet} onChange={(e) => setAuthForm({ ...authForm, diet: e.target.value })}>
                  <option value="veg">Vegetarian</option><option value="nonveg">Non-vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option>
                </select>
                <input placeholder="Allergens (comma separated, e.g. peanut, dairy)" value={authForm.allergens} onChange={(e) => setAuthForm({ ...authForm, allergens: e.target.value })} />
                <input type="number" min="1" placeholder="Default budget (₹)" value={authForm.default_budget} onChange={(e) => setAuthForm({ ...authForm, default_budget: e.target.value })} />
              </>}
              <button type="submit" disabled={authLoading}>{authLoading ? "Please wait..." : authMode === "register" ? "Create account" : "Log in"}</button>
            </form>
            {authMessage && <p role="status">{authMessage}</p>}
          </div>
        )}

        {!genieToken.trim() && <>
          <input type="password" className="token-input" aria-label="Test token" placeholder="Or paste a test token" value={genieToken} onChange={(e) => setGenieToken(e.target.value)} />
        </>}

        {genieToken.trim() ? (
          <div className="genie-workspace">
            <GenieChat
              token={genieToken.trim()}
              onCartChange={() =>
                setCartRefreshKey((previous) => previous + 1)
              }
            />

            <LiveCart
              token={genieToken.trim()}
              refreshKey={cartRefreshKey}
            />
            <button type="button" onClick={() => setGenieToken("")}>Log out</button>
          </div>
        ) : (
          <p className="genie-token-message">
            Your authenticated AI food assistant will appear here.
          </p>
        )}
      </section>

      {/* Hero Section */}
      <section className="hero" id="restaurants">
        <h1>Good food. Good mood.</h1>

        <p>
          Find your favourite restaurants with Twiggy Genie.
        </p>

        <input
          type="text"
          placeholder="Search restaurants, cities or cuisines..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />

        {/* Customer Location */}
        <div className="location-section">
          <button
            className="location-button"
            onClick={getCustomerLocation}
            disabled={locationLoading}
          >
            {locationLoading
              ? "Getting Location..."
              : customerLocation
              ? "📍 Refresh My Location"
              : "📍 Use My Location"}
          </button>

          {locationMessage && (
            <p className="location-message">{locationMessage}</p>
          )}
        </div>

        {/* Restaurant Filters */}
        <div className="filters">
          <select
            value={selectedCity}
            onChange={(e) => setSelectedCity(e.target.value)}
          >
            <option value="All">All Cities</option>
            <option value="Bengaluru">Bengaluru</option>
            <option value="Mumbai">Mumbai</option>
            <option value="Delhi">Delhi</option>
            <option value="Hyderabad">Hyderabad</option>
            <option value="Pune">Pune</option>
            <option value="Chennai">Chennai</option>
          </select>

          <select
            value={selectedCuisine}
            onChange={(e) => setSelectedCuisine(e.target.value)}
          >
            <option value="All">All Cuisines</option>
            <option value="South Indian">South Indian</option>
            <option value="North Indian">North Indian</option>
            <option value="Biryani">Biryani</option>
            <option value="Chinese">Chinese</option>
            <option value="Street Food">Street Food</option>
            <option value="Healthy">Healthy</option>
            <option value="Seafood">Seafood</option>
            <option value="Desserts">Desserts</option>
          </select>

          <select
            value={minRating}
            onChange={(e) => setMinRating(e.target.value)}
          >
            <option value="0">All Ratings</option>
            <option value="3">3+ Stars</option>
            <option value="4">4+ Stars</option>
            <option value="4.5">4.5+ Stars</option>
          </select>

          <select
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
          >
            <option value="All">Any Price</option>
            <option value="200">Up to ₹200</option>
            <option value="300">Up to ₹300</option>
            <option value="400">Up to ₹400</option>
            <option value="500">Up to ₹500</option>
            <option value="600">Up to ₹600</option>
          </select>

          <select
            value={maxSpiceLevel}
            onChange={(e) => setMaxSpiceLevel(e.target.value)}
          >
            <option value="All">Any Spice Level</option>
            <option value="1">Mild (0–1) 🌶️</option>
            <option value="2">Medium (0–2) 🌶️🌶️</option>
            <option value="3">Spicy (0–3) 🌶️🌶️🌶️</option>
            <option value="5">Very Spicy (0–5) 🔥</option>
          </select>

          {/* Sort By */}
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
          >
            <option value="rating">⭐ Highest Rated</option>
            <option value="price">💰 Lowest Price</option>
            <option value="distance" disabled={!customerLocation}>
              📍 Nearest Distance
            </option>
            <option value="eta" disabled={!customerLocation}>
              🛵 Lowest Delivery Time
            </option>
          </select>

          <label className="vegetarian-filter">
            <input
              type="checkbox"
              checked={vegetarianOnly}
              onChange={(e) => setVegetarianOnly(e.target.checked)}
            />
            Restaurants with Vegetarian Options 🌱
          </label>

          <label className="vegetarian-filter">
            <input
              type="checkbox"
              checked={jainFriendlyOnly}
              onChange={(e) => setJainFriendlyOnly(e.target.checked)}
            />
            Jain-Friendly Restaurants 🙏
          </label>
        </div>

        {/* Allergen Exclusion */}
        <div className="allergen-section">
          <h3>🚫 Exclude Allergens</h3>
          <p>Select ingredients you want to avoid in your food.</p>

          <div className="allergen-options">
            {allergenOptions.map((allergen) => (
              <label
                className="vegetarian-filter"
                key={allergen.value}
              >
                <input
                  type="checkbox"
                  checked={excludedAllergens.includes(allergen.value)}
                  onChange={() => handleAllergenChange(allergen.value)}
                />
                {allergen.label}
              </label>
            ))}
          </div>
        </div>
      </section>

      {/* Restaurant Section */}
      <main className="restaurant-section">
        <h2>Explore Restaurants</h2>

        <p className="subtitle">
          Discover amazing places to satisfy your cravings.
        </p>

        {loading ? (
          <p>Loading restaurants...</p>
        ) : (
          <>
            <p className="count">
              Showing {filteredRestaurants.length} restaurants
              {" | "}
              {sortBy === "rating"
                ? "⭐ Highest rated first"
                : sortBy === "price"
                ? "💰 Lowest actual dish price first"
                : sortBy === "distance"
                ? "📍 Nearest restaurants first"
                : "🛵 Lowest estimated delivery time first"}
            </p>

            {!customerLocation && (
              <p className="subtitle">
                Use the location button to see restaurant distances
                and estimated delivery times.
              </p>
            )}

            {/* Selected Restaurant and Full-width Menu */}
            {selectedRestaurant && (
              <section className="selected-restaurant-area">
                <div className="selected-restaurant-card">
                  {renderRestaurantCard(selectedRestaurant, true)}

                  <button
                    className="selected-close-button"
                    onClick={closeMenu}
                  >
                    Close Menu ✕
                  </button>
                </div>

                {/* Full-width Menu */}
                <section
                  className="menu-section"
                  ref={menuSectionRef}
                >
                  <div className="menu-heading">
                    <div>
                      <h2>{selectedRestaurant.name} - Menu</h2>
                      <p>
                        {selectedRestaurant.city} |{" "}
                        {selectedRestaurant.cuisine}
                      </p>
                    </div>

                    <button
                      className="close-button"
                      onClick={closeMenu}
                    >
                      Close ✕
                    </button>
                  </div>

                  {/* Menu Loading */}
                  {menuLoading ? (
                    <p>Loading menu...</p>
                  ) : menuError ? (
                    <p className="error-message">{menuError}</p>
                  ) : (
                    <>
                      <p className="count">
                        Available dishes: {menu.length}
                      </p>

                      {menu.length === 0 ? (
                        <p>
                          No dishes match your selected preferences.
                          Try changing your filters.
                        </p>
                      ) : (
                        <div className="dish-grid">
                          {menu.map((dish) => (
                            <div className="dish-card" key={dish.id}>
                              <h3>{dish.name}</h3>

                              <p>
                                {dish.veg_type === "veg"
                                  ? "🟢 Vegetarian"
                                  : "🔴 Non-Vegetarian"}
                              </p>

                              <p>
                                {dish.jain_friendly
                                  ? "🙏 Jain Friendly"
                                  : "Jain Friendly: No"}
                              </p>

                              <p>🌶️ Spice Level: {dish.spice_level}/5</p>
                              <p>💰 Price: ₹{dish.price}</p>
                              <p>
                                ⏱️ Preparation: {dish.prep_minutes} minutes
                              </p>
                              <p>⭐ Rating: {dish.rating}</p>

                              <p>
                                Allergens:{" "}
                                {dish.allergens?.length
                                  ? dish.allergens.join(", ")
                                  : "None listed"}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </>
                  )}

                  {/* Personalized Recommendations */}
                  <div className="recommendation-area">
                    <h2>✨ Personalized Dish Recommendations</h2>

                    <p>
                      Find the best dishes based on your selected food
                      preferences.
                    </p>

                    <button
                      className="recommend-button"
                      onClick={getRecommendations}
                      disabled={recommendationLoading}
                    >
                      {recommendationLoading
                        ? "Finding Dishes..."
                        : "Get My Recommendations"}
                    </button>

                    {recommendationError && (
                      <p className="error-message">
                        {recommendationError}
                      </p>
                    )}

                    {recommendations && (
                      <>
                        <h3 className="recommendation-count">
                          Recommended Dishes:{" "}
                          {recommendations.recommendation_count ??
                            recommendations.recommendations.length}
                        </h3>

                        {recommendations.recommendations.length === 0 ? (
                          <p>
                            No dishes match your preferences.
                            Try changing your filters.
                          </p>
                        ) : (
                          <div className="dish-grid">
                            {recommendations.recommendations.map((dish) => (
                              <div
                                className="dish-card recommended-card"
                                key={dish.id}
                              >
                                <span className="recommended-label">
                                  ⭐ Recommended
                                </span>

                                <h3>{dish.name}</h3>

                                <p>
                                  {dish.veg_type === "veg"
                                    ? "🟢 Vegetarian"
                                    : "🔴 Non-Vegetarian"}
                                </p>

                                <p>
                                  {dish.jain_friendly
                                    ? "🙏 Jain Friendly"
                                    : "Jain Friendly: No"}
                                </p>

                                <p>🌶️ Spice Level: {dish.spice_level}/5</p>
                                <p>💰 Price: ₹{dish.price}</p>
                                <p>⭐ Rating: {dish.rating}</p>

                                <p>
                                  Allergens:{" "}
                                  {dish.allergens?.length
                                    ? dish.allergens.join(", ")
                                    : "None listed"}
                                </p>
                              </div>
                            ))}
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </section>
              </section>
            )}

            {/* Remaining Restaurant Cards */}
            <div className="restaurant-grid">
              {filteredRestaurants
                .filter(
                  (restaurant) =>
                    restaurant.id !== selectedRestaurant?.id
                )
                .map((restaurant) => (
                  <div
                    className="restaurant-item"
                    key={restaurant.id}
                  >
                    {renderRestaurantCard(restaurant)}
                  </div>
                ))}
            </div>

            {filteredRestaurants.length === 0 && (
              <p>No restaurants found. Try another search.</p>
            )}
          </>
        )}
      </main>
    </div>
  );
}

export default App;
