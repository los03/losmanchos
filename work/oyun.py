import random

def main():
    hedef = random.randint(1, 100)
    deneme = 0
    print("1-100 arası bir sayı tuttum. Tahmin et!")
    while True:
        try:
            tahmin = int(input("Tahminin: "))
        except (ValueError, EOFError):
            print("Geçerli bir sayı gir.")
            continue
        deneme += 1
        if tahmin < hedef:
            print("Daha büyük.")
        elif tahmin > hedef:
            print("Daha küçük.")
        else:
            print(f"Bildin! {deneme} denemede.")
            break

if __name__ == "__main__":
    main()
