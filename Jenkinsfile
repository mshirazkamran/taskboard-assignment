pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    // Fires when GitHub's webhook calls http://<jenkins>:8080/github-webhook/
    triggers {
        githubPush()
    }

    environment {
        NOTIFY_EMAIL = 'shiraz@taskboard.test'
    }

    stages {

        // ---------------------------------------------------------------- Stage 1
        stage('Code Linting') {
            agent {
                docker {
                    image 'ghcr.io/astral-sh/uv:python3.14-bookworm-slim'
                    reuseNode true            // run inside this image but in the same workspace
                }
            }
            environment {
                HOME = "${WORKSPACE}"         // uv needs a writable home/cache as the Jenkins user
                UV_CACHE_DIR = "${WORKSPACE}/.uv-cache"
            }
            steps {
                echo 'Linting the source code with Ruff'
                sh '''
                    mkdir -p reports
                    set +e
                    uv run --frozen --only-dev ruff check app tests --output-format=full > reports/lint-report.txt
                    status=$?
                    cat reports/lint-report.txt
                    exit $status
                '''
            }
            post {
                always {
                    archiveArtifacts artifacts: 'reports/lint-report.txt', allowEmptyArchive: true
                }
            }
        }

        // ---------------------------------------------------------------- Stage 2
        stage('Code Build') {
            agent {
                docker {
                    image 'ghcr.io/astral-sh/uv:python3.14-bookworm-slim'
                    reuseNode true
                }
            }
            environment {
                HOME = "${WORKSPACE}"
                UV_CACHE_DIR = "${WORKSPACE}/.uv-cache"
            }
            steps {
                echo 'Installing dependencies and building the application'
                sh '''
                    uv sync --frozen --no-dev
                    uv run --frozen --no-dev python -m compileall -q app
                    uv run --frozen --no-dev python -c "import app.main; print('Build check OK: app imports cleanly')"
                '''
            }
        }

        // ---------------------------------------------------------------- Stage 3
        stage('Containerized Deployment') {
            steps {
                echo 'Removing old containers'
                sh 'docker compose down -v --remove-orphans || true'
                echo 'Building the web image and starting web + database containers'
                sh 'docker compose up -d --build --wait db web'
                echo 'Verifying the application answers on its designated port (8083)'
                sh 'curl -fsS http://localhost:8083/health'
                sh 'docker compose ps'
            }
        }

        // ---------------------------------------------------------------- Stage 4
        stage('Containerized Selenium Testing') {
            steps {
                echo 'Building the Selenium test image and running it against the deployed app'
                sh '''
                    mkdir -p reports
                    rm -f reports/report.xml
                    docker compose up -d --wait selenium
                    docker compose build tests
                    docker compose --profile test run --rm --user "$(id -u):$(id -g)" tests
                '''
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'reports/report.xml'
                    archiveArtifacts artifacts: 'reports/report.xml', allowEmptyArchive: true
                    sh 'docker compose stop selenium || true'
                }
            }
        }
    }

    // ------------------------------------------------------------------- Stage 5
    // `always` = runs on success AND on failure, so the email is sent either way.
    post {
        always {
            echo 'Sending e-mail notification'
            emailext(
                to: env.NOTIFY_EMAIL,
                subject: "[Jenkins] ${env.JOB_NAME} #${env.BUILD_NUMBER} - ${currentBuild.currentResult}",
                body: """Pipeline finished.

Build number : ${env.BUILD_NUMBER}
Status       : ${currentBuild.currentResult}
Build URL    : ${env.BUILD_URL}

The Selenium test report (report.xml, JUnit XML) is attached when the test stage was reached.
""",
                attachmentsPattern: 'reports/report.xml'
            )
        }
    }
}
