def filter_jobs(links, keywords):
    lower_keywords = [k.lower() for k in keywords]
    filtered = []

    for link in links:
        target = link.lower()
        if any(keyword in target for keyword in lower_keywords):
            filtered.append(link)

    filtered = list(dict.fromkeys(filtered))
    print(f"Filtered {len(filtered)} jobs from {len(links)} scraped")
    return filtered