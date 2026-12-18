async function showDestinationSuggestions(trip, apiUrl) {
    document.getElementById("destinationSuggestions")?.remove();

    const itinerary = document.getElementById("itinerary");
    if (!itinerary) {
        return;
    }

    const section = document.createElement("section");
    section.id = "destinationSuggestions";
    section.style.marginTop = "1.5rem";
    itinerary.after(section);

    const heading = document.createElement("h3");
    heading.textContent = `Explore ${trip.destination}`;
    section.appendChild(heading);

    const status = document.createElement("p");
    status.setAttribute("role", "status");
    status.textContent = "Searching for attractions and restaurants…";
    section.appendChild(status);

    const interests = trip.interests || [];
    const params = new URLSearchParams({ destination: trip.destination });

    for (const interest of interests) {
        params.append("interests", interest);
    }

    const vegetarian = interests.some(
        interest => interest.toLowerCase().includes("vegetarian")
    );

    try {
        const response = await fetch(
            `${apiUrl}/destination-suggestions?${params.toString()}`
        );

        if (!response.ok) {
            throw new Error(`Suggestions request failed with HTTP ${response.status}`);
        }

        const suggestions = await response.json();

        // The user may have generated another trip while this search ran.
        if (!section.isConnected) {
            return;
        }

        const groups = [
            ["Recommended attractions", suggestions.attractions],
            [
                vegetarian ? "Vegetarian restaurants" : "Restaurants",
                suggestions.restaurants,
            ],
        ];

        for (const [label, names] of groups) {
            const groupHeading = document.createElement("h4");
            groupHeading.textContent = label;
            section.appendChild(groupHeading);

            if (!names.length) {
                const message = document.createElement("p");
                message.textContent = "No suggestions found for this search.";
                section.appendChild(message);
                continue;
            }

            const list = document.createElement("ul");
            for (const name of names) {
                const item = document.createElement("li");
                item.textContent = name;
                list.appendChild(item);
            }

            section.appendChild(list);
        }

        status.remove();
    } catch {
        status.textContent = "Suggestions are temporarily unavailable.";
    }
}