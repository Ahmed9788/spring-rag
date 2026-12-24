"""The question set. Written by an AI assistant (Claude) from the docs, then checked again by the
same assistant against the source text. team_check.csv has a sample for the team to check by hand.

Each line:  question | short answer | key text that must be in the source | source section(s)
P:name means the record of one configuration property. Several sources = any of them is correct.
"A OR B" as key text = the source must have at least one of them.

Run:  python questions/make_questions.py     Out: questions/questions.jsonl, questions/team_check.csv
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from chunking import read_jsonl
from config import PROPERTIES_FILE, SECTIONS_FILE

# The question names the exact thing
EXACT = """
server.tomcat.threads.max default value | 200 | 200 | P:server.tomcat.threads.max
server.compression.min-response-size default | 2KB (2048 bytes) | min-response-size | P:server.compression.min-response-size, howto.webserver.enable-response-compression
default of server.shutdown | graceful | graceful OR raceful shutdown is enabled by default | P:server.shutdown, web.graceful-shutdown
server.servlet.session.timeout default value | 30m (30 minutes) | 30m | P:server.servlet.session.timeout
spring.servlet.multipart.max-file-size default | 1MB | 1MB | P:spring.servlet.multipart.max-file-size, howto.spring-mvc.multipart-file-uploads
spring.jpa.open-in-view default value | true | open-in-view | P:spring.jpa.open-in-view, data.sql.jpa-and-spring-data.open-entity-manager-in-view
What does spring.jpa.show-sql do? | It turns on logging of SQL statements | logging of SQL statements | P:spring.jpa.show-sql
spring.lifecycle.timeout-per-shutdown-phase default | 30s | 30s | P:spring.lifecycle.timeout-per-shutdown-phase
spring.data.redis.port default | 6379 | 6379 | P:spring.data.redis.port
spring.liquibase.change-log default path | classpath:/db/changelog/db.changelog-master.yaml | db.changelog-master.yaml | P:spring.liquibase.change-log
spring.task.scheduling.pool.size default value | 1 | `1` | P:spring.task.scheduling.pool.size
spring.task.execution.pool.core-size default value | 8 | `8` | P:spring.task.execution.pool.core-size
spring.thymeleaf.cache default | true | `true` | P:spring.thymeleaf.cache
server.tomcat.accesslog.enabled default value | false | `false` | P:server.tomcat.accesslog.enabled
spring.jpa.hibernate.ddl-auto supported values | none, validate, update, create, create-drop | create-drop | howto.data-initialization.using-hibernate
spring.config.on-not-found property | It makes startup ignore missing config locations | on-not-found | features.external-config.files.optional-prefix
@ConditionalOnMissingBean | Includes a bean only when no such bean exists already | ConditionalOnMissingBean | features.developing-auto-configuration.condition-annotations.bean-conditions
@ConditionalOnProperty havingValue matchIfMissing | Attributes for more advanced property checks | matchIfMissing | features.developing-auto-configuration.condition-annotations.property-conditions
@LocalServerPort annotation | Injects the port the test server really uses | LocalServerPort | howto.webserver.discover-port, testing.spring-boot-applications.with-running-server
@DataJpaTest | Tests Spring Data JPA only: scans @Entity classes and configures repositories | DataJpaTest | testing.spring-boot-applications.autoconfigured-spring-data-jpa
@MockitoBean | Defines a Mockito mock for a bean in the ApplicationContext | MockitoBean | testing.spring-boot-applications.mocking-beans
@DynamicPropertySource | A static method that adds dynamic property values to the Environment | DynamicPropertySource | testing.testcontainers.dynamic-properties
OutputCaptureExtension JUnit | Captures System.out and System.err | System.err | testing.utilities.output-capture
@EmbeddedKafka | Runs tests with an embedded Kafka broker | EmbeddedKafka | messaging.kafka.embedded
@KafkaListener | Turns a bean method into a Kafka listener endpoint | KafkaListener | messaging.kafka.receiving
@RabbitListener | Turns a bean method into a RabbitMQ listener endpoint | RabbitListener | messaging.amqp.rabbitmq09.receiving, messaging.amqp.rabbitmq.receiving
ExitCodeGenerator interface | Lets a bean or exception give the exit code for SpringApplication.exit() | ExitCodeGenerator | features.spring-application.application-exit
AbstractFailureAnalyzer | Base class to write your own FailureAnalyzer | AbstractFailureAnalyzer | howto.application.failure-analyzer
RandomValuePropertySource random.int | Injects random values such as ${random.int} | random.int | features.external-config.random-values
YamlPropertiesFactoryBean | Loads YAML as Properties | YamlPropertiesFactoryBean | features.external-config.yaml.directly-loading
InMemoryHttpExchangeRepository | Stores the last 100 HTTP exchanges by default | last 100 | actuator.http-exchanges
spring.devtools.restart.trigger-file | Names the file that must change to trigger a restart check | trigger-file | using.devtools.restart.triggerfile, P:spring.devtools.restart.trigger-file
org.springframework.boot.ignore label | Makes Spring Boot ignore a Docker Compose container | org.springframework.boot.ignore | features.dev-services.docker-compose.skipping
spring.docker.compose.lifecycle-management values | none, start-only, start-and-stop | start-only | features.dev-services.docker-compose.lifecycle
management.tracing.sampling.probability default | 0.1, so 10% of requests | sampling.probability | P:management.tracing.sampling.probability, actuator.micrometer-tracing.sampling
logging.structured.format.console | Turns on structured logging on the console in the chosen format | logging.structured.format.console | features.logging.structured, P:logging.structured.format.console
spring.batch.job.enabled | Set it to false to stop running the batch job at startup | spring.batch.job.enabled | io.spring-batch.running-jobs-on-startup, P:spring.batch.job.enabled
spring.quartz.job-store-type | Chooses where Quartz jobs are stored, for example jdbc | job-store-type | io.quartz, P:spring.quartz.job-store-type
spring.r2dbc.generate-unique-name | Gives each test context its own embedded database | generate-unique-name | data.sql.r2dbc.embedded, P:spring.r2dbc.generate-unique-name
spring.cache.caffeine.spec example | maximumSize=500,expireAfterAccess=600s | expireAfterAccess=600s | io.caching.provider.caffeine
"""

# The question describes the need in everyday words
DESCRIPTIVE = """
How can I make my application start faster by creating objects only when they are needed? | Turn on lazy initialization | lazy initialization | features.spring-application.lazy-initialization
How do I replace the logo text printed when the program starts? | Add a banner.txt file to the classpath or set spring.banner.location | banner.txt | features.spring-application.banner
How do I run some code once right after the application has started? | Implement ApplicationRunner or CommandLineRunner | CommandLineRunner | features.spring-application.command-line-runner
Which database connection pool is chosen automatically, and why? | HikariCP, preferred for its performance and concurrency | HikariCP | data.sql.datasource.connection-pool
How do I let the app start even if an extra settings file is missing? | Put the optional: prefix before the location | optional: | features.external-config.files.optional-prefix
Can passwords in my settings files be encrypted out of the box? | No, there is no built-in support; use hook points or Spring Cloud Vault | does not provide any built-in support | features.external-config.encrypting
How should I turn a dotted setting name into an operating system variable name? | Replace dots with underscores, remove dashes, use uppercase | Convert to uppercase | features.external-config.typesafe-configuration-properties.relaxed-binding.environment-variables
How can I use different settings for production and for my own laptop? | Use profiles with profile-specific files such as application-prod.properties | rofile | features.external-config.files.profile-specific, features.profiles, howto.properties-and-configuration.change-configuration-depending-on-the-environment
How do I switch on several profiles together with a single name? | Define a profile group | profile group | features.profiles.groups
How do I save the log output to a file and not only show it on screen? | Set logging.file.name or logging.file.path | logging.file.path OR logging.file.name | features.logging.file-output, howto.logging
How do I stop old log files from filling the disk? | Use the rolling policy properties, such as max-history and total-size-cap | max-history | features.logging.file-rotation
How can I change the log level of many related packages with one line? | Define a log group and set its level | logging.group.tomcat | features.logging.log-groups
How do I print logs as JSON for a log collection tool? | Turn on structured logging (ECS, GELF or Logstash) | Logstash | features.logging.structured
How do I finish the requests in progress before the server stops? | Graceful shutdown does it, and it is on by default | raceful shutdown | web.graceful-shutdown
What happens to new requests while the server is stopping? | They are not accepted; the server stops taking them at the network layer | network layer | web.graceful-shutdown.rejecting-requests-during-the-grace-period
Where should I put images and CSS files so the browser can load them? | In /static (or /public, /resources, /META-INF/resources) on the classpath | /static | web.servlet.spring-mvc.static-content, web.reactive.webflux.static-content
How do I show a home page when someone opens the site root? | Add an index.html file in a static location or an index template | index.html | web.servlet.spring-mvc.welcome-page, web.reactive.webflux.welcome-page
How do I allow a web page from another domain to call my API? | Configure CORS with @CrossOrigin or addCorsMappings | CrossOrigin | web.servlet.spring-mvc.cors
What is the user name and password when I just add the security library? | User name is user; the password is random and printed in the log | random | web.security
How do I add my own user accounts for login? | Provide your own UserDetailsService bean | UserDetailsService | howto.security.change-user-details-service-and-add-user-accounts
How do I create the tables and insert starting rows from SQL files at startup? | Put schema.sql and data.sql on the classpath | data.sql | howto.data-initialization.using-basic-sql-scripts
How can I work with two different databases in one application? | Define a second DataSource bean with defaultCandidate=false and a qualifier | defaultCandidate=false | howto.data-access.configure-two-datasources
How do I look at my in-memory database from the browser? | Use the H2 console | H2 console | data.sql.h2-web-console
Can I use a database during development without installing one? | Yes, use an embedded database such as H2 or HSQL | embedded | data.sql.datasource.embedded
How do I let users upload bigger files? | Raise the multipart limits, for example spring.servlet.multipart.max-file-size | max-file-size | howto.spring-mvc.multipart-file-uploads, P:spring.servlet.multipart.max-file-size
How do I replace the plain default error page with my own? | Add your own error page, for example a file in the /error directory | whitelabel OR error page | howto.spring-mvc.customize-whitelabel-error-page, web.servlet.spring-mvc.error-handling.error-pages, web.reactive.webflux.error-handling.error-pages
How do I make responses smaller to save bandwidth? | Turn on response compression with server.compression.enabled | server.compression.enabled | howto.webserver.enable-response-compression, P:server.compression.enabled
How do I record every request that reaches the web server in a file? | Turn on access logs, for example server.tomcat.accesslog.enabled | accesslog.enabled | howto.webserver.configure-access-logs, P:server.tomcat.accesslog.enabled
I do not want Tomcat. How do I run on a different server? | Exclude the Tomcat starter and add another one, such as Jetty | spring-boot-starter-jetty | howto.webserver.use-another
The app is behind a load balancer and builds links with the wrong host. What should I do? | Use the forwarded headers support | X-Forwarded-Host | howto.webserver.use-behind-a-proxy-server
How do I start my jar automatically when a Linux machine boots? | Install it as a systemd service | systemd | howto.deployment.installing.system-d
How do I find out why something was or was not configured automatically? | Look at the ConditionEvaluationReport with DEBUG logging or the conditions endpoint | ConditionEvaluationReport OR conditions report | howto.application.troubleshoot-auto-configuration, using.auto-configuration.replacing, features.spring-application.startup-failure
How do I write a program that is not a website at all? | Use SpringApplication and turn off the web environment | web applications OR WebApplicationType | howto.application.non-web-application, features.spring-application.web-environment
How do I stop the framework from setting up something I do not want? | Exclude the auto-configuration class with exclude or spring.autoconfigure.exclude | spring.autoconfigure.exclude | using.auto-configuration.disabling-specific
In which package should the main class be? | In a root package above the other classes | root package | using.structuring-your-code.locating-the-main-class
Why is it bad to write classes without a package line? | Annotations such as @ComponentScan would read every class from every jar | every jar | using.structuring-your-code.using-the-default-package
Why do my page changes show immediately when I use the developer tools? | Devtools turns off the caching options | disables the caching options | using.devtools.property-defaults
Which files can I change without causing a restart during development? | Files in /static, /public, /templates, /resources and similar | /templates | using.devtools.restart.excluding-resources
How do I replace a real service with a fake one in a test? | Use @MockitoBean | Mockito | testing.spring-boot-applications.mocking-beans
How do I test my web endpoints without starting a real server? | @SpringBootTest uses a mock environment by default, with MockMvc | MockMvc | testing.spring-boot-applications.with-mock-environment
How do I avoid port conflicts when tests start a real server? | Use WebEnvironment.RANDOM_PORT | RANDOM_PORT | testing.spring-boot-applications.with-running-server, howto.webserver.discover-port
How do I turn caching off while running tests? | Use @AutoConfigureCache to get a no-op cache | no-op | io.caching.testing
Why could sending an email block my application forever? | Some default mail timeouts are infinite; set them | infinite | io.email
How does Kubernetes know that my app can receive traffic? | From the readiness probe at /actuator/health/readiness | eadiness | actuator.endpoints.kubernetes-probes, features.spring-application.application-availability.readiness
Should the liveness check test the database? | No, or Kubernetes may restart all instances when the database fails | should not depend on health checks for external systems | actuator.endpoints.kubernetes-probes.external-state
Why do I see stars instead of values on the environment monitoring page? | Values are sanitized by default because they can be sensitive | sanitized | actuator.endpoints.sanitization
How do I connect a log line to the request trace it belongs to? | Use the correlation IDs that are added with Micrometer Tracing | orrelation ID | actuator.micrometer-tracing.logging
How do I add the region name to all my measurements? | Set common tags with management.metrics.tags | management.metrics.tags.region | actuator.metrics.customizing.common-tags
How do I renew HTTPS certificates without restarting the server? | Use an SSL bundle with reload-on-update | reload-on-update | features.ssl.reloading, features.ssl.reloading.lets-encrypt
Is it faster to run the jar as it is or to extract it first? | Extracted is faster and recommended in production | exploded | packaging.efficient.unpacking
"""

# Both an exact name and a described need
MIXED = """
How do I see all actuator endpoints over HTTP and not only health? | Set management.endpoints.web.exposure.include | management.endpoints.web.exposure.include | actuator.endpoints.exposing, P:management.endpoints.web.exposure.include
Why do I get 403 when I send a POST to the loggers endpoint? | CSRF protection is on by default | 403 | actuator.endpoints.security.csrf
How do I run the actuator on another port than the main application? | Set management.server.port | management.server.port | actuator.monitoring.customizing-management-server-port, howto.actuator.change-http-port-or-address, P:management.server.port
How can I turn off the actuator over HTTP completely? | Set management.server.port to -1 or exclude all endpoints | -1 | actuator.monitoring.disabling-http-endpoints
How do I change a logger to DEBUG while the app is running, using the actuator? | POST {"configuredLevel": "DEBUG"} to the logger resource | configuredLevel | actuator.loggers.configure
How does Prometheus read metrics from a Spring Boot app? | It scrapes /actuator/prometheus, which must be exposed | /actuator/prometheus | actuator.metrics.export.prometheus
How do I show the git branch and commit in the info endpoint? | Have a git.properties file on the classpath | git.properties | actuator.endpoints.info.git-commit-information, howto.build.generate-git-info
Why does ddl-auto become create-drop with H2 but none with MySQL? | It is create-drop only for embedded databases without Flyway or Liquibase | create-drop | howto.data-initialization.using-hibernate, data.sql.jpa-and-spring-data.creating-and-dropping, P:spring.jpa.hibernate.ddl-auto
How does Hibernate turn a camelCase entity name into a table name in Spring Boot? | CamelCaseToUnderscoresNamingStrategy: lower case with underscores | CamelCaseToUnderscoresNamingStrategy | howto.data-access.configure-hibernate-naming-strategy
How do I use Jedis in place of Lettuce for Redis? | Exclude lettuce-core and add the jedis dependency | lettuce-core | howto.nosql.jedis-instead-of-lettuce
How do I force a connection pool other than HikariCP? | Set spring.datasource.type | spring.datasource.type | data.sql.datasource.connection-pool, P:spring.datasource.type
What Java version do I need for spring.threads.virtual.enabled? | Java 21 or later; Java 24 or later is recommended | Java 21 | features.spring-application.virtual-threads
Do thread pool settings still work after I enable virtual threads? | No, they have no effect any more | don't have an effect anymore OR Doesn't have an effect if virtual threads | features.spring-application.virtual-threads, P:server.tomcat.threads.max, P:spring.task.execution.pool.core-size, P:spring.task.scheduling.pool.size
If both logging.file.name and logging.file.path are set, which one wins? | logging.file.name; the path is ignored | is ignored | features.logging.file-output
Should I use @Value or @ConfigurationProperties if I need SpEL? | @Value; @ConfigurationProperties does not evaluate SpEL | SpEL | features.external-config.typesafe-configuration-properties.vs-value-annotation
How do I check that values in a @ConfigurationProperties class are valid? | Annotate it with @Validated and add constraint annotations | Validated | features.external-config.typesafe-configuration-properties.validation
What unit is used if I write only a number for a Duration property? | Milliseconds, unless @DurationUnit is given | milliseconds as the default unit | features.external-config.typesafe-configuration-properties.conversion.durations
How do I write 10 megabytes in a DataSize property? | 10MB | 10MB | features.external-config.typesafe-configuration-properties.conversion.data-sizes
How do spring.profiles.include and spring.profiles.active work together? | include adds profiles on top of the active ones | spring.profiles.include | features.profiles.adding-active-profiles
If spring.profiles.active is prod,live, which application file wins? | The last one, application-live.properties | last-wins | features.external-config.files.profile-specific
How do I name my own starter, and can it begin with spring-boot? | Do not start with spring-boot; use acme-spring-boot-starter | acme-spring-boot-starter | features.developing-auto-configuration.custom-starter.naming
How do I load several application.properties files mounted by Kubernetes in different folders? | Use a wildcard location | ildcard | features.external-config.files.wildcard-locations
When does Docker Compose support say that a container is ready, and how do I turn off that TCP check? | Ready when a TCP connection works; use the readiness-check.tcp.disable label | readiness-check.tcp.disable | features.dev-services.docker-compose.readiness
Which job runs at startup if my Spring Batch app has more than one Job bean? | The one named in spring.batch.job.name | spring.batch.job.name | io.spring-batch.running-jobs-on-startup, P:spring.batch.job.name
How do I log in with Google using OAuth2 client registration? | Use the google provider defaults with a client id and secret | google | security.oauth2.client.common-providers
How do I switch off the default web security with a SecurityFilterChain? | Add a bean of type SecurityFilterChain | SecurityFilterChain | web.security.spring-mvc, howto.security.switch-off-spring-boot-configuration
How do I validate method parameters with jakarta.validation annotations? | Annotate the class with @Validated and have a JSR-303 implementation | Validated | io.validation
How do I disable devtools restart completely when a library breaks with it? | Set the spring.devtools.restart.enabled System property to false before run | spring.devtools.restart.enabled | using.devtools.restart.disable
Why is GET /projects/spring-boot.json not matched by my @GetMapping? | Suffix pattern matching is disabled by default | suffix pattern matching | web.servlet.spring-mvc.content-negotiation
How do I use JdbcClient in my own bean? | Inject it; it is auto-configured when a NamedParameterJdbcTemplate exists | JdbcClient | data.sql.jdbc-client
"""

# About Spring or close to it, but the docs do not answer it. The second part = words to search
# for, to check that the docs really have no answer.
UNANSWERABLE = """
How do I change the colors of Swagger UI? | swagger
How do I set up a Resilience4j circuit breaker? | resilience4j
How do I register my service in Eureka? | eureka
How do I limit each user to 100 requests per minute? | requests per minute, rate limiting
How do I define routes in Spring Cloud Gateway? | gateway route
How do I map DTOs with MapStruct? | mapstruct
How do I create a realm in Keycloak? | keycloak
How do I create a QR code from a controller? | qr code
How do I send an SMS with Twilio? | twilio
What is the default value of server.port.retry-count? | server.port.retry
What does spring.datasource.auto-backup do? | auto-backup
What does the @SpringBootRetryable annotation do? | springbootretryable
How much does commercial support for Spring Boot cost per year? | pricing, per year
Does Quarkus use less memory than Spring Boot? | quarkus
How do I deploy to DigitalOcean App Platform? | digitalocean
How do I use Spring Boot with Dagger instead of the normal dependency injection? | dagger
How do I add a payment page with Stripe? | stripe
How do I write a Jenkins pipeline for my Spring Boot project? | jenkins
How do I add a React front end to the same jar? | react.js, reactjs, react front
What is the maximum number of beans in one ApplicationContext? | maximum number of beans
"""

OFF_TOPIC = """
How do I bake a chocolate cake?
Who won the football world cup in 2022?
What is the capital of Australia?
Write me a poem about the sea.
How do I train a YOLO model on my own images?
What is the weather in Cairo tomorrow?
How do I solder a surface mount resistor?
Which laptop is best for gaming?
Translate good morning to French.
How do I lose weight quickly?
"""

REVIEWERS = ["Ahmed Tamer", "Hazem", "Shawky"]


def main():
    sources = {s["id"]: s for s in read_jsonl(SECTIONS_FILE) + read_jsonl(PROPERTIES_FILE)}
    all_text = "\n".join(s["text"] for s in sources.values()).lower()
    items, errors = [], []

    for kind, block in (("exact", EXACT), ("descriptive", DESCRIPTIVE), ("mixed", MIXED)):
        for line in block.strip().split("\n"):
            q, answer, key, src = [x.strip() for x in line.split(" | ")]
            gold = [s.strip().replace("P:", "property.") for s in src.split(",")]
            for g in gold:
                if g not in sources:
                    errors.append(f"no such section: {g}   ({q})")
                elif not any(k in sources[g]["title"] + sources[g]["text"] for k in key.split(" OR ")):
                    errors.append(f"'{key}' is not in {g}   ({q})")
            items.append({"question": q, "type": kind, "answer": answer, "gold": gold})
    for line in UNANSWERABLE.strip().split("\n"):
        q, words = line.split(" | ")
        for w in words.split(","):
            if w.strip() in all_text:
                errors.append(f"docs mention '{w.strip()}'   ({q})")
        items.append({"question": q, "type": "unanswerable", "answer": "NOT IN DOCS", "gold": []})
    for q in OFF_TOPIC.strip().split("\n"):
        items.append({"question": q, "type": "off_topic", "answer": "OFF TOPIC", "gold": []})

    if errors:
        print(f"{len(errors)} problems:\n  " + "\n  ".join(errors))
        sys.exit(1)

    # Every third question is "dev": used to choose settings. The rest is "test": only for final numbers.
    seen = {}
    for i, item in enumerate(items):
        n = seen[item["type"]] = seen.get(item["type"], 0) + 1
        item.update(id=f"q{i + 1:03d}", split="dev" if n % 3 == 1 else "test")
    with open(HERE / "questions.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    # The team checks a sample by hand: 10 each, spread over all the types
    order = [it for k in ("descriptive", "mixed", "exact", "unanswerable") for it in items if it["type"] == k]
    sample = {it["id"]: REVIEWERS[n % 3] for n, it in enumerate(order[i * len(order) // 30] for i in range(30))}
    review = HERE / "team_check.csv"
    if review.exists():
        print("team_check.csv already exists, not overwritten (it may hold your answers)")
    else:
        with open(review, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "checked by", "type", "question", "answer", "link", "OK? (yes/no)", "note"])
            for it in items:
                if it["id"] in sample:
                    links = "\n".join(sources[g]["url"] + (f"  [{g[9:]}]" if g.startswith("property.") else "") for g in it["gold"])
                    w.writerow([it["id"], sample[it["id"]], it["type"], it["question"], it["answer"], links, "", ""])
    print(len(items), "questions:", seen)


if __name__ == "__main__":
    main()
