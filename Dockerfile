# Use the official Redis base image
FROM redis:7.2-alpine

# Optional: copy your custom redis.conf
# COPY redis.conf /usr/local/etc/redis/redis.conf

# Expose port 6379
EXPOSE 6379

# Start Redis server (using config if provided)
CMD ["redis-server"]
