FROM eclipse-temurin@sha256:affcab5356e1270ac35d2361ee83135af2f03e8d580eca78a6d5d6fdbf048db0
ARG APP=backend
WORKDIR /app
COPY ${APP}/target/*.jar /app/app.jar
COPY .runtime/jacoco.jar /opt/jacoco.jar
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=60"
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
