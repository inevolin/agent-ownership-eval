# Correct sliding-window rate limits

The rate limiter uses fixed time buckets, which allows bursts across bucket boundaries. Replace this with a sliding window.

- RateLimiter(limit, window) allows at most limit accepted requests per key. A request at time now counts previous accepted requests whose timestamps are strictly greater than now - window. An event exactly window seconds old has expired.
- limit must be a positive integer and window a positive finite number. Otherwise raise ValueError.
- RateLimiter.allow(key, now, cost=1) returns True and records the request if it fits; otherwise returns False and records nothing. cost must be a positive integer no greater than limit, otherwise raise ValueError.
- now must be finite and nonnegative. Time may stay equal but must not move backwards for the same key, even after a rejected request. Raise ValueError for invalid time without changing state. Different keys have independent clocks.
- RateLimiter.remaining(key, now) returns remaining capacity at that time and follows the same clock rules.
- Service.handle(user, now) returns {"allowed": bool, "remaining": int}. It uses the same limiter for all users.
