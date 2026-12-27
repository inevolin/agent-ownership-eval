# Normalize URLs for cache keys

The URL cache treats equivalent URLs as different and removes useful query parameters. Implement these normalization rules in urlnorm.normalize.normalize_url(url):

- Accept only absolute http and https URLs with a hostname. Otherwise raise ValueError. Reject URLs containing user information (username or password) with ValueError.
- Lowercase the scheme and hostname. Remove default ports 80 for http and 443 for https. Keep other ports. Keep brackets around IPv6 hosts. Invalid ports raise ValueError.
- Preserve path case. An empty path becomes /. Do not otherwise change the path.
- Parse query parameters, preserving blank values and repeated values. Remove parameters whose decoded name starts with utm_ (case-sensitive). Sort by decoded parameter name using a stable sort, preserving the original order of values for the same name.
- Encode query names and values with urllib.parse.quote, using safe="" and uppercase percent escapes. Spaces become %20. Emit name=value even for blank values. Omit ? if no parameters remain.
- Preserve fragments exactly, including an empty fragment marker if present in the original URL.
- urlnorm.cache.LinkCache and urlnorm.links.same_link must use this shared normalization.
