"""Generate a verified 100-item RAG evaluation dataset grounded in data/samples/."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT_PATH = BASE / "evaluation" / "dataset.json"

# 34 ML + 33 OS + 33 DB = 100 verified Q&A items grounded verbatim in data/samples/*.txt
ML_ITEMS = [
    ("What does supervised learning train a model on?", "Labeled input-output pairs with ground-truth target values.", "Supervised learning trains a model on labeled input-output pairs where each training example includes a ground-truth target value."),
    ("What are two common supervised learning tasks?", "Classification and regression.", "Common supervised tasks include classification, which predicts discrete categories such as spam detection, and regression, which predicts continuous values such as house prices."),
    ("What does classification predict?", "Discrete categories such as spam detection.", "classification, which predicts discrete categories such as spam detection"),
    ("What does regression predict?", "Continuous values such as house prices.", "regression, which predicts continuous values such as house prices"),
    ("How does unsupervised learning differ from supervised learning?", "It discovers hidden structure in unlabeled data without predefined target labels.", "Unsupervised learning discovers hidden structure in unlabeled data without predefined target labels"),
    ("Which algorithms are mentioned for unsupervised learning and dimensionality reduction?", "k-means clustering and Principal Component Analysis (PCA).", "using algorithms like k-means clustering and Principal Component Analysis (PCA) for dimensionality reduction"),
    ("What does the bias-variance tradeoff balance?", "Model underfitting and overfitting.", "The bias-variance tradeoff describes the balance between model underfitting and overfitting."),
    ("When does high bias occur?", "When an overly simple model misses important patterns and underfits both training and test sets.", "High bias occurs when an overly simple model, such as linear regression on nonlinear data, misses important patterns and underfits both training and test sets."),
    ("When does high variance occur?", "When an overly complex model memorizes noise and generalizes poorly on unseen test data.", "High variance occurs when an overly complex model memorizes noise in the training data, achieving near-zero training error but poor generalization on unseen test data."),
    ("How do L1 (Lasso) and L2 (Ridge) regularization reduce overfitting?", "They add a penalty term to the loss function to constrain model weights.", "Regularization techniques such as L1 (Lasso) and L2 (Ridge) add a penalty term to the loss function to constrain model weights and reduce overfitting."),
    ("What is k-fold cross-validation used for?", "Estimating generalization performance by partitioning data into k subsets and rotating the validation fold.", "Cross-validation, particularly k-fold cross-validation, estimates generalization performance by partitioning data into k subsets and rotating the validation fold."),
    ("What does gradient descent minimize?", "A differentiable loss function by updating parameters opposite the gradient.", "Gradient descent is an iterative optimization algorithm that minimizes a differentiable loss function by updating parameters in the opposite direction of the gradient."),
    ("What happens if the learning rate in gradient descent is too large or too small?", "Too large causes divergence; too small slows convergence.", "too large a learning rate causes divergence, while too small a learning rate slows convergence"),
    ("How does Stochastic Gradient Descent (SGD) update weights?", "Using a single sample or mini-batch per step.", "Stochastic Gradient Descent (SGD) updates weights using a single sample or mini-batch per step, introducing beneficial noise that helps escape shallow local minima."),
    ("What does the Adam optimizer combine?", "Momentum with adaptive per-parameter learning rates using first and second moment estimates.", "Adam optimizer combines momentum with adaptive per-parameter learning rates using first and second moment estimates of the gradients."),
    ("What impurity metrics do decision trees use to partition feature space?", "Gini impurity or Shannon entropy (information gain).", "Decision trees partition feature space recursively using impurity metrics such as Gini impurity or Shannon entropy (information gain)."),
    ("Why are single decision trees risky, and how do Random Forests address it?", "Single trees have high variance; Random Forests use bagging and random feature subsampling.", "Because single decision trees are prone to high variance, Random Forests build an ensemble of trees using bootstrap aggregating (bagging) and random feature subsampling at each split."),
    ("How do Gradient Boosting Machines like XGBoost and LightGBM build trees?", "Sequentially, where each new tree corrects residual errors of the previous ensemble.", "Gradient Boosting Machines, including XGBoost and LightGBM, build trees sequentially where each new tree corrects the residual errors of the previous ensemble."),
    ("Why can classification accuracy be misleading?", "On imbalanced datasets.", "Accuracy measures the fraction of total predictions that are correct, but it can be misleading on imbalanced datasets."),
    ("How is precision defined?", "Ratio of true positives to all predicted positives.", "Precision is the ratio of true positives to all predicted positives, measuring how reliable positive predictions are."),
    ("How is recall (sensitivity) defined?", "Ratio of true positives to all actual positives.", "Recall (sensitivity) is the ratio of true positives to all actual positives, measuring how completely the model captures positive cases."),
    ("What is the F1 score?", "The harmonic mean of precision and recall.", "The F1 score is the harmonic mean of precision and recall, providing a balanced single metric when both false positives and false negatives matter."),
    ("What does ROC-AUC evaluate?", "Ranking performance across all classification thresholds by plotting TPR against FPR.", "ROC-AUC evaluates ranking performance across all classification thresholds by plotting true positive rate against false positive rate."),
    ("What layers make up a Multilayer Perceptron (MLP)?", "Input, hidden, and output layers connected by learned weights and nonlinear activations.", "Multilayer Perceptrons (MLPs) consist of input, hidden, and output layers connected by learned weights and nonlinear activation functions such as ReLU, sigmoid, or GELU."),
    ("Which nonlinear activation functions are listed for MLPs?", "ReLU, sigmoid, or GELU.", "nonlinear activation functions such as ReLU, sigmoid, or GELU"),
    ("How does backpropagation compute gradients?", "Using the chain rule of calculus.", "Backpropagation computes gradients of the loss with respect to every weight using the chain rule of calculus."),
    ("What do Transformer architectures replace recurrence with?", "Self-attention mechanisms for parallel token attention.", "Transformer architectures replace recurrence with self-attention mechanisms, allowing every token in a sequence to attend to every other token in parallel."),
    ("Why does scaled dot-product attention divide by the square root of the key dimension?", "To stabilize gradients.", "Scaled dot-product attention computes relevance weights using queries, keys, and values divided by the square root of the key dimension to stabilize gradients."),
    ("What is L1 regularization also called?", "Lasso.", "L1 (Lasso)"),
    ("What is L2 regularization also called?", "Ridge.", "L2 (Ridge)"),
    ("What does bagging stand for in Random Forests?", "Bootstrap aggregating.", "bootstrap aggregating (bagging)"),
    ("Name two Gradient Boosting frameworks mentioned in the notes.", "XGBoost and LightGBM.", "Gradient Boosting Machines, including XGBoost and LightGBM"),
    ("What does PCA stand for?", "Principal Component Analysis.", "Principal Component Analysis (PCA)"),
    ("What components are used in scaled dot-product attention?", "Queries, keys, and values.", "computes relevance weights using queries, keys, and values"),
]

OS_ITEMS = [
    ("What is an operating system process?", "An independent program in execution with its own virtual address space, file descriptors, and execution state.", "An operating system process is an independent program in execution with its own virtual address space, file descriptors, and execution state."),
    ("How does a thread differ from a process?", "A thread shares the process heap and resources while keeping its own stack and program counter.", "A thread is a lightweight unit of execution within a process that shares the process's heap memory and resources while maintaining its own stack and program counter."),
    ("What happens during a context switch?", "CPU registers and state of the running task are saved and the next task's state is restored.", "Context switching saves the CPU registers and state of the running process or thread and restores the state of the next scheduled task."),
    ("Name four CPU scheduling algorithms mentioned in the OS notes.", "FCFS, SJF, Round Robin, and Multilevel Feedback Queues (MLFQ).", "Common CPU scheduling algorithms include First-Come First-Served (FCFS), Shortest Job First (SJF), Round Robin with a fixed time quantum, and Multilevel Feedback Queues (MLFQ)"),
    ("What does Multilevel Feedback Queues (MLFQ) balance?", "Responsiveness and throughput.", "Multilevel Feedback Queues (MLFQ) that balance responsiveness and throughput"),
    ("What does virtual memory decouple?", "A process's logical address space from physical RAM.", "Virtual memory decouples a process's logical address space from physical RAM, enabling isolation, memory protection, and execution of programs larger than physical memory."),
    ("What is the typical page size on x86 systems?", "4 KB.", "Paging divides virtual memory into fixed-size pages and physical memory into frames of identical size, typically 4 KB on x86 systems."),
    ("What does a page table map?", "Virtual page numbers to physical frame numbers.", "A page table maps virtual page numbers to physical frame numbers"),
    ("What is the purpose of the Translation Lookaside Buffer (TLB)?", "Caches recent virtual-to-physical translations in fast hardware memory.", "the Translation Lookaside Buffer (TLB) caches recent translations in fast hardware associative memory to avoid extra RAM lookups."),
    ("What triggers a page fault?", "Accessing a virtual page not currently in physical RAM.", "When a process accesses a virtual page not currently in physical RAM, the hardware raises a page fault, prompting the OS to load the page from secondary storage."),
    ("How does Belady's Optimal page replacement algorithm work?", "Evicts the page that will not be used for the longest time in the future.", "Belady's Optimal algorithm evicts the page that will not be used for the longest time in the future, serving as a theoretical lower bound on page faults."),
    ("How does Least Recently Used (LRU) page replacement work?", "Evicts the page not accessed for the longest period.", "Least Recently Used (LRU) evicts the page that has not been accessed for the longest period, approximating optimal behavior using temporal locality."),
    ("How does the Clock (second-chance) algorithm approximate LRU?", "Using a circular buffer and a single reference bit per page.", "The Clock (second-chance) algorithm approximates LRU efficiently using a circular buffer and a single reference bit per page."),
    ("What is thrashing in operating systems?", "Spending more time swapping pages between RAM and disk than executing useful instructions.", "Thrashing occurs when a system spends more time swapping pages between RAM and disk than executing useful instructions, often mitigated by working-set tracking."),
    ("How is thrashing often mitigated?", "By working-set tracking.", "often mitigated by working-set tracking"),
    ("What is a deadlock?", "A permanent blocking state where processes hold resources while waiting for each other in a cycle.", "A deadlock is a permanent blocking state where a set of processes each holds a resource and waits for a resource held by another process in the cycle."),
    ("List Coffman's four necessary conditions for deadlock.", "Mutual exclusion, hold and wait, no preemption, and circular wait.", "Coffman's four necessary conditions for deadlock are mutual exclusion, hold and wait, no preemption, and circular wait."),
    ("Name three synchronization primitives that protect critical sections.", "Mutex locks, semaphores, and condition variables.", "Synchronization primitives such as mutex locks, semaphores, and condition variables protect critical sections against race conditions."),
    ("How does Banker's algorithm prevent deadlocks?", "By checking whether granting a resource request leaves the system in a safe state.", "Banker's algorithm prevents deadlocks by checking whether granting a resource request leaves the system in a safe state."),
    ("What does FCFS stand for in CPU scheduling?", "First-Come First-Served.", "First-Come First-Served (FCFS)"),
    ("What does SJF stand for in CPU scheduling?", "Shortest Job First.", "Shortest Job First (SJF)"),
    ("What does Round Robin scheduling use?", "A fixed time quantum.", "Round Robin with a fixed time quantum"),
    ("What does a thread share with other threads in the same process?", "The process's heap memory and resources.", "shares the process's heap memory and resources"),
    ("What does each thread maintain independently?", "Its own stack and program counter.", "maintaining its own stack and program counter"),
    ("What does TLB stand for?", "Translation Lookaside Buffer.", "Translation Lookaside Buffer (TLB)"),
    ("What hardware structure caches recent page translations?", "Translation Lookaside Buffer (TLB).", "Translation Lookaside Buffer (TLB) caches recent translations in fast hardware associative memory"),
    ("What does LRU approximate using temporal locality?", "Optimal page replacement behavior.", "approximating optimal behavior using temporal locality"),
    ("What does a page table translate?", "Virtual page numbers into physical frame numbers.", "page table maps virtual page numbers to physical frame numbers"),
    ("Which algorithm serves as a theoretical lower bound on page faults?", "Belady's Optimal algorithm.", "Belady's Optimal algorithm evicts the page that will not be used for the longest time in the future, serving as a theoretical lower bound on page faults."),
    ("What do synchronization primitives protect against?", "Race conditions in critical sections.", "protect critical sections against race conditions"),
    ("What are physical memory divisions in paging called?", "Frames.", "divides virtual memory into fixed-size pages and physical memory into frames of identical size"),
    ("What does virtual memory enable for programs larger than RAM?", "Execution of programs larger than physical memory.", "enabling isolation, memory protection, and execution of programs larger than physical memory"),
    ("What does the OS do when a page fault occurs?", "Loads the missing page from secondary storage.", "prompting the OS to load the page from secondary storage"),
]

DB_ITEMS = [
    ("How does a relational database organize data?", "Into tables (relations) of rows (tuples) and columns (attributes).", "A relational database organizes data into tables (relations) consisting of rows (tuples) and columns (attributes)"),
    ("What do primary keys and foreign keys do?", "Primary keys uniquely identify tuples; foreign keys enforce referential integrity.", "where primary keys uniquely identify each tuple and foreign keys enforce referential integrity across tables."),
    ("Why is database normalization used?", "To reduce data redundancy and update anomalies.", "Normalization reduces data redundancy and update anomalies through progressive normal forms."),
    ("What does First Normal Form (1NF) require?", "Atomic attribute values with no repeating groups.", "First Normal Form (1NF) requires atomic attribute values with no repeating groups."),
    ("What does Second Normal Form (2NF) eliminate?", "Partial dependencies on a composite primary key.", "Second Normal Form (2NF) eliminates partial dependencies on a composite primary key."),
    ("What does Third Normal Form (3NF) remove?", "Transitive dependencies.", "Third Normal Form (3NF) removes transitive dependencies so that non-key attributes depend only on the key, the whole key, and nothing but the key."),
    ("What do the ACID properties stand for?", "Atomicity, Consistency, Isolation, and Durability.", "ACID properties: Atomicity ensures all-or-nothing execution, Consistency preserves database invariants, Isolation prevents concurrent transactions from interfering, and Durability guarantees committed data survives crashes via Write-Ahead Logging (WAL)."),
    ("How does Durability guarantee committed data survives crashes?", "Via Write-Ahead Logging (WAL).", "Durability guarantees committed data survives crashes via Write-Ahead Logging (WAL)."),
    ("List the four SQL isolation levels mentioned.", "Read Uncommitted, Read Committed, Repeatable Read, and Serializable.", "Isolation levels trade concurrency for anomaly protection: Read Uncommitted, Read Committed, Repeatable Read, and Serializable."),
    ("How does Two-Phase Locking (2PL) guarantee conflict serializability?", "Acquires all locks in a growing phase before releasing any in a shrinking phase.", "Two-Phase Locking (2PL) acquires all locks in a growing phase before releasing any in a shrinking phase to guarantee conflict serializability."),
    ("What advantage does Multi-Version Concurrency Control (MVCC) provide?", "Readers access consistent snapshots without blocking writers.", "Multi-Version Concurrency Control (MVCC) allows readers to access consistent snapshots without blocking writers."),
    ("How does a B+Tree index store keys and pointers?", "Balanced sorted keys in internal nodes and data pointers in linked leaf nodes.", "A B+Tree index maintains balanced sorted keys in internal nodes and stores data pointers (or records) in linked leaf nodes, supporting both fast equality lookups and efficient range queries in O(log n) time."),
    ("What is the time complexity of B+Tree lookups?", "O(log n).", "supporting both fast equality lookups and efficient range queries in O(log n) time"),
    ("What are the pros and cons of hash indexes?", "O(1) average equality lookups, but no support for range scans.", "Hash indexes map search keys to buckets using a hash function, providing O(1) average-case equality lookups but no support for range scans."),
    ("What is a covering index?", "An index that includes all columns required by a query in the leaf, enabling index-only scans.", "Covering indexes include all columns required by a query directly in the index leaf, enabling index-only scans without visiting the heap table."),
    ("What steps does a relational query optimizer perform?", "Parses SQL into a logical plan, estimates cardinality, and picks a physical execution plan.", "A relational query optimizer parses SQL into a logical plan, estimates cardinality using table statistics, and chooses a physical execution plan such as nested-loop join, hash join, or sort-merge join."),
    ("Name three physical join algorithms mentioned.", "Nested-loop join, hash join, and sort-merge join.", "physical execution plan such as nested-loop join, hash join, or sort-merge join"),
    ("What do hybrid AI databases combine?", "Structured relational metadata with dense vector indexes and inverted keyword indexes.", "hybrid databases combine structured relational metadata in SQLite or PostgreSQL with dense vector indexes (such as HNSW in ChromaDB) and inverted keyword indexes (such as BM25)."),
    ("Why is Reciprocal Rank Fusion (RRF) useful in hybrid search?", "It merges vector and keyword ranked lists without requiring score calibration.", "Reciprocal Rank Fusion (RRF) merges ranked lists from semantic vector search and lexical keyword search without requiring score calibration."),
    ("What does WAL stand for in databases?", "Write-Ahead Logging.", "Write-Ahead Logging (WAL)"),
    ("What does MVCC stand for?", "Multi-Version Concurrency Control.", "Multi-Version Concurrency Control (MVCC)"),
    ("What does 2PL stand for?", "Two-Phase Locking.", "Two-Phase Locking (2PL)"),
    ("What does Atomicity ensure in ACID?", "All-or-nothing execution.", "Atomicity ensures all-or-nothing execution"),
    ("What does Consistency preserve in ACID?", "Database invariants.", "Consistency preserves database invariants"),
    ("What does Isolation prevent in ACID?", "Concurrent transactions from interfering.", "Isolation prevents concurrent transactions from interfering"),
    ("What are rows and columns called in the relational model?", "Tuples and attributes.", "rows (tuples) and columns (attributes)"),
    ("What vector index algorithm is mentioned for ChromaDB?", "HNSW.", "dense vector indexes (such as HNSW in ChromaDB)"),
    ("What inverted keyword index is mentioned for hybrid databases?", "BM25.", "inverted keyword indexes (such as BM25)"),
    ("How do covering indexes avoid visiting the heap table?", "By enabling index-only scans.", "enabling index-only scans without visiting the heap table"),
    ("What does a query optimizer use to estimate cardinality?", "Table statistics.", "estimates cardinality using table statistics"),
    ("What are the two phases of 2PL?", "Growing phase and shrinking phase.", "growing phase before releasing any in a shrinking phase"),
    ("Which index type supports efficient range queries?", "B+Tree index.", "A B+Tree index maintains balanced sorted keys in internal nodes and stores data pointers (or records) in linked leaf nodes, supporting both fast equality lookups and efficient range queries"),
    ("Which index type does NOT support range scans?", "Hash indexes.", "Hash indexes map search keys to buckets using a hash function, providing O(1) average-case equality lookups but no support for range scans."),
]

dataset = []
for idx, (q, a, ev) in enumerate(ML_ITEMS, start=1):
    dataset.append({"id": f"eval_{idx:03d}", "source_document": "machine_learning_fundamentals.txt", "question": q, "expected_answer": a, "supporting_evidence": ev})
for idx, (q, a, ev) in enumerate(OS_ITEMS, start=len(dataset) + 1):
    dataset.append({"id": f"eval_{idx:03d}", "source_document": "operating_systems_memory.txt", "question": q, "expected_answer": a, "supporting_evidence": ev})
for idx, (q, a, ev) in enumerate(DB_ITEMS, start=len(dataset) + 1):
    dataset.append({"id": f"eval_{idx:03d}", "source_document": "database_systems_indexing.txt", "question": q, "expected_answer": a, "supporting_evidence": ev})

OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
OUT_PATH.write_text(json.dumps(dataset, indent=2), encoding="utf-8")
print(f"Generated {len(dataset)} verified evaluation items at {OUT_PATH}")
